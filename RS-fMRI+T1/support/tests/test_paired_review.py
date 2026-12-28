"""Use synthetic volumes to verify masked registration panels and reviewer linkage."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import nibabel as nib
import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(LAB / 'support/workflow'))
sys.path.insert(0, str(LAB / 'support/pipeline'))
from support.pipeline._shared import read, sha, write
from support.workflow import _paired_review as review


def plan_for(root, count=1):
    plan = [dict(ptid=f'999_S_99{i:02d}', epi_image_id=str(i+200), epi_date='2020-01-01',
                 reference=str(i+100), alternative=str(i+300), reference_date='2020-01-01',
                 alternative_date='2020-01-22') for i in range(count)]
    for arm in review.ARMS:
        base = root / arm / 'derivatives/fmriprep'
        files = {}
        for case in plan:
            sub = 'sub-' + case['ptid'].replace('_', '')
            ses = 'ses-EPII' + case['epi_image_id'] + 'T1I' + case[arm]
            space = review.SPACES[0] if arm == 'reference' else review.SPACES[1]
            prefix = f'{sub}_{ses}'
            for mod, suffix, step in [('anat', f'_space-{space}_desc-preproc_T1w', 1),
                                      ('func', f'_task-rest_space-{space}_boldref', 2)]:
                path = base / sub / ses / mod / (prefix + suffix + '.nii.gz')
                path.parent.mkdir(parents=True)
                grid = np.indices([24 // step] * 3) * step - 12
                values = np.exp(-np.square(grid).sum(axis=0) / 90)
                nib.save(nib.Nifti1Image(values, np.diag([step, step, step, 1])), path)
                files[str(path.relative_to(base))] = sha(path)
        receipt = root / arm / '03-imaging/fmriprep-publication.json'
        receipt.parent.mkdir()
        receipt.write_text(json.dumps(dict(schema=1, root=str(base), files_sha256=files)))
    return plan


def filled(out):
    rows = read(out / 'ratings.tsv')
    for r in rows:
        r.update(reviewer='R01', review_date='2026-01-01' if r['round'] == '1' else '2026-01-15',
                 decision='pass')
    return rows


def test_render_only_published_session_images_and_bind_hashes(tmp_path):
    plan = plan_for(tmp_path)
    packet = tmp_path / 'review'
    packet.mkdir()
    inputs = {}
    summary = review.prepare(SimpleNamespace(plan=tmp_path), packet, inputs, plan)
    assert summary['rendered'] == 2 and summary['repeats'] == 1
    key = read(packet / 'key.tsv')
    assert len(inputs) == 6 and {r['space'] for r in key} == set(review.SPACES)
    ids = {r['blind_id'] for r in key}
    assert len(ids) == 3 and {r['blind_id'] for r in filled(packet)} == ids
    assert '999_S_' not in (packet / 'ratings.tsv').read_text()
    assert 'alternative' not in (packet / 'ratings.tsv').read_text()
    for panel in (packet / 'panels').glob('*.png'):
        data = panel.read_bytes()
        assert panel.stem in ids and data.startswith(b'\x89PNG')
        assert b'999S99' not in data and b'999_S_' not in data
    ratings = tmp_path / 'scored.tsv'
    write(ratings, filled(packet))
    decisions, stats = review.load_reviews(packet, ratings, inputs)
    assert decisions == {(plan[0]['ptid'], arm): 'pass' for arm in review.ARMS}
    assert stats['agreement'] == 1 and stats['kappa'] is None
    next((packet / 'panels').glob('*.png')).write_bytes(b'changed')
    with pytest.raises(ValueError, match='panel changed'):
        review.load_reviews(packet, ratings, {})
    next((tmp_path / 'reference').rglob('*_boldref.nii.gz')).write_bytes(b'changed')
    with pytest.raises(ValueError, match='publication'):
        review._images(tmp_path / 'reference', plan[0], 'reference', {})


def test_missing_images_are_unverified_and_no_mismatched_session_substitution(tmp_path):
    plan = plan_for(tmp_path)
    plan[0]['reference'] = '888'
    (tmp_path / 'alternative/03-imaging/fmriprep-publication.json').unlink()
    stats = review.prepare(SimpleNamespace(plan=tmp_path), tmp_path, {}, plan)
    assert stats['panel_status'] == {'missing_matched_images': 1, 'missing_publication': 1}
    assert not list((tmp_path / 'panels').iterdir())
    scores, agreement = review.load_reviews(tmp_path, tmp_path / 'ratings.tsv', {})
    assert set(scores.values()) == {'unverified'}
    assert agreement['repeats'] == 0 and agreement['agreement'] is None


def test_shared_anatomy_requires_a_hash_for_the_exact_session(tmp_path):
    row, = plan_for(tmp_path)
    study = tmp_path / 'reference'
    base = study / 'derivatives/fmriprep'
    source, = base.rglob('*_T1w.nii.gz')
    sub, ses = source.parts[-4:-2]
    moved = base / sub / 'anat' / source.name.replace('_' + ses, '').replace('_res-2', '')
    moved.parent.mkdir()
    source.rename(moved)
    rel = str(moved.relative_to(base))
    path = study / '03-imaging/fmriprep-publication.json'
    publication = json.loads(path.read_text())
    publication['files_sha256'][rel] = sha(moved)
    path.write_text(json.dumps(publication))
    assert not review._images(study, row, 'reference', {})[0]
    path = path.with_name('preprocessed-pairs.json')
    case = dict(subject=sub[4:], session=ses[4:], status='published', epi_image_id=row['epi_image_id'],
                t1_image_id='111', artifacts_sha256={'fmriprep/' + rel: sha(moved)})
    path.write_text(json.dumps(dict(acquisitions=[case])))
    assert not review._images(study, row, 'reference', {})[0]
    case['t1_image_id'] = row['reference']
    path.write_text(json.dumps(dict(acquisitions=[case])))
    assert review._images(study, row, 'reference', {})[0][review.SPACES[0]][0] == moved


def test_delay_rater_blinding_and_agreement(tmp_path, monkeypatch):
    plan = plan_for(tmp_path, 3)
    monkeypatch.setattr(review, '_panel', lambda files, path: path.write_bytes(b'panel'))
    stats = review.prepare(SimpleNamespace(plan=tmp_path), tmp_path, {}, plan)
    assert stats['repeats'] == 2
    key = read(tmp_path / 'key.tsv')
    rows = filled(tmp_path)
    path = tmp_path / 'results.tsv'
    for field, value, message in [('blind_id', 'not-issued', 'blind IDs'), ('round', '1', 'blind IDs'),
                                  ('reviewer', 'other', 'same reviewer'),
                                  ('review_date', '2026-01-14', '14 days'), ('decision', 'fail', 'reason')]:
        write(path, [*rows[:-1], dict(rows[-1], **{field: value})])
        with pytest.raises(ValueError, match=message):
            review.load_reviews(tmp_path, path, {})
    write(path, rows[:-1])
    with pytest.raises(ValueError, match='every blinded panel'):
        review.load_reviews(tmp_path, path, {})
    target = (key[-1]['ptid'], key[-1]['arm'])
    for r, item in zip(rows, key):
        if (item['ptid'], item['arm']) == target:
            r.update(decision='uncertain', reason='Limited coverage')
    write(path, list(reversed(rows)))
    result, stats = review.load_reviews(tmp_path, path, {})
    assert stats['kappa'] == stats['agreement'] == 1
    rows[-1].update(decision='pass', reason='')
    write(path, rows)
    result, stats = review.load_reviews(tmp_path, path, {})
    assert result[target] == 'uncertain'
    assert stats['kappa'] == 0 and stats['agreement'] == 0.5
