"""Synthetic checks for the study-level review and binding commands."""
from importlib import import_module
import json
from pathlib import Path
import runpy
import sys

import pytest

from test_study_commands import cli, imaging, make_existing_original, mayo_phase_row, study_inputs
from test_source_qc import write
from test_xcpd_integrated import cfg, finalrow
from support.pipeline._shared import read, sha


@pytest.fixture
def cohort(tmp_path, monkeypatch, imaging, cfg):
    """Run real cohort aggregation against one synthetic, already processed run."""
    xcpd = import_module('🔴05-postprocessing-XCP-D.code.xcpd_integrated_qc._04_01_seeded_xcpd')
    folder = tmp_path / '03-imaging'
    app = xcpd.Pipeline.__new__(xcpd.Pipeline)
    app.root, app.config_id = folder, 'test'
    app.hub = folder / 'postprocessing/test'
    app.hub.mkdir(parents=True)
    app.cfg = dict(cfg, repo=str(imaging.PIPELINE))
    pair = folder / 'results/synthetic/pair'
    row = dict(finalrow(), source_pair=str(pair), site='999')
    xcpd.save(app.stage_dir(pair) / 'pre_qc.json', dict(config_id='test', rows=[row]))
    app.pairs = lambda: [pair]
    app.merge = lambda rows: rows
    app.verify_final_output_files = lambda row: None
    monkeypatch.setattr(xcpd.Pipeline, 'completed_study', lambda path: app)
    monkeypatch.setattr(imaging, 'qc_pairs', lambda folder, app: None)
    (folder / 'xcpd.json').write_text('{}')
    flags = folder / 'cohort-iqms/all_IQMs_with_QC_flags_clean.tsv'
    xcpd.tsv(flags, [dict(sub=row['sub'], ses=row['ses'], exclude_mriqc=0)])
    entry = imaging.LAB / '🔴07-quality-control/code/06_00_review_cohort.py'

    def run(*args):
        monkeypatch.setattr(sys, 'argv', [str(entry), str(tmp_path), *args])
        runpy.run_path(str(entry), run_name='__main__')

    return app, folder / 'finalization.json', run


def test_preview_then_review_small_site_and_finalize(cohort, capsys):
    xcpd = import_module('🔴05-postprocessing-XCP-D.code.xcpd_integrated_qc._04_01_seeded_xcpd')
    app, pointer, run = cohort
    visual = app.hub / 'visual_review.tsv'
    report = app.hub / 'review-preview.tsv'
    run('preview')
    assert 'Pending reviews: 1/1' in capsys.readouterr().out
    assert read(report)[0]['euler_qc_status'] == 'insufficient_reference'
    assert read(report)[0]['provisional_status'] == 'pending_review'
    review, = xcpd.table(visual)
    assert 'anatomical_insufficient_reference' in review['review_reason']
    review.update(visual_qc_status='pass', reviewer='Reviewer A', review_date='2026-11-19')
    xcpd.tsv(visual, [review])
    revision = sha(visual)
    with pytest.raises(SystemExit, match='1'):
        run('finalize', '--cohort-complete')
    assert '--allow-pending' in capsys.readouterr().err
    assert not pointer.exists() and not (app.hub / 'finalizations').exists()
    assert sha(app.hub / 'manual_review_history' / (revision + '.tsv')) == revision
    review.update(euler_visual_qc_status='pass', euler_visual_qc_reason='Reviewed surfaces and registration')
    xcpd.tsv(visual, [review])
    run('preview')
    assert read(report)[0]['provisional_status'] == 'include'
    assert xcpd.table(visual)[0]['reviewer'] == 'Reviewer A'
    assert not pointer.exists() and not (app.hub / 'finalizations').exists()
    run('finalize', '--cohort-complete')
    receipt = json.loads(pointer.read_text())
    master = Path(receipt['final_qc'])
    assert sha(master) == receipt['sha256'] and receipt['pending_reviews'] == 0
    assert len(read(master.with_name('final_included_runs.tsv'))) == 1
    for command in [('preview',), ('finalize', '--cohort-complete')]:
        with pytest.raises(SystemExit, match='1'):
            run(*command)
        assert json.loads(pointer.read_text()) == receipt and sha(master) == receipt['sha256']


def test_intentional_deferral_keeps_pending_runs_out_of_inclusion(cohort):
    app, pointer, run = cohort
    with pytest.raises(SystemExit, match='2'):
        run('preview', '--allow-pending')
    run('finalize', '--cohort-complete', '--allow-pending')
    receipt = json.loads(pointer.read_text())
    assert receipt['pending_reviews'] == 1 and receipt['allow_pending'] is True
    master = Path(receipt['final_qc'])
    assert read(master)[0]['final_qc_status'] == 'pending_review'
    assert read(master.with_name('final_included_runs.tsv')) == []


@pytest.mark.parametrize('direction,decision,expected', [
    ('PA', '', 'include'), ('Indeterminate', '', 'include'), (None, '', 'include'),
    ('AP', 'pass', 'include'), ('AP', 'fail', 'exclude'), ('AP', 'pending', 'pending_review'),
])
def test_phase_review_from_bound_json_to_final_inclusion(cohort, imaging, monkeypatch, direction, decision, expected):
    from openpyxl import load_workbook
    xcpd = import_module('🔴05-postprocessing-XCP-D.code.xcpd_integrated_qc._04_01_seeded_xcpd')

    app, pointer, run = cohort
    folder, study = pointer.parent, pointer.parent.parent
    tables = study_inputs(study)
    mayo = tables / 'MAYO_GO2.csv'
    if direction is None:
        mayo.unlink()
    else:
        write(mayo, [mayo_phase_row('200', direction)])
    make_existing_original(study, study / 'nifti_from_dicom')
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    # Even explicit recovery must leave an existing, conflicting JSON direction untouched.
    options = ['--mayo-qc', mayo] if decision == 'fail' else []
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    cli('🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', study, *options)
    receipt = study / '02-bids/binding/07.binding-receipt.json'
    plan, = json.loads((receipt.parent / '05.execution-plans.json').read_text())
    imaging.settings(folder / 'cohort.json', dict(receipt=receipt, sha256=sha(receipt), epi_keys=[plan['epi_key']]))
    pair, = app.pairs()
    sub, ses = 'sub-' + plan['subject'], 'ses-' + plan['session']
    monkeypatch.setattr(imaging, 'qc_pairs', lambda folder, app: {pair: (sub, ses)})
    pre = app.stage_dir(pair) / 'pre_qc.json'
    data = xcpd.load(pre)
    data['rows'][0].update(sub=sub, ses=ses, ptid=plan['ptid'], epi_image_id='200', mt1_image_id='100')
    xcpd.save(pre, data)
    xcpd.tsv(folder / 'cohort-iqms/all_IQMs_with_QC_flags_clean.tsv', [dict(sub=sub, ses=ses, exclude_mriqc=0)])
    visual, preview = app.hub / 'visual_review.tsv', app.hub / 'review-preview.tsv'
    run('preview')
    review, = xcpd.table(visual)
    status = {'AP': 'mismatch', 'PA': 'match'}.get(direction, 'not_comparable')
    assert review['phase_qc_status'] == status and review['phase_json_direction'] == 'j'
    assert read(preview)[0]['epi_image_id'] == '200' and read(preview)[0]['mt1_image_id'] == '100'
    review.update(visual_qc_status='pass', euler_visual_qc_status='pass', euler_visual_qc_reason='Surface review',
                  reviewer='Reviewer A', review_date='2026-11-19')
    xcpd.tsv(visual, [review])
    if decision:
        with pytest.raises(SystemExit):
            run('finalize', '--cohort-complete')
        assert not pointer.exists()
        assert read(preview)[0]['reason'] == 'phase_encoding_mismatch_review_pending'
        assert read(preview)[0]['phase_expected_direction'] == 'j-'
        sheet = load_workbook(study / 'metadata/pipeline_errors.xlsx')['Errors']
        headers, *rows = sheet.values
        assert any(r['Status'] == 'Held' and r['EPI Image ID'] == '200' and 'Mayo AP (j-)' in r['Reason']
                   for r in (dict(zip(headers, row)) for row in rows))
        review.update(phase_review_status='pass', phase_review_reason=' ')
        xcpd.tsv(visual, [review])
        run('preview')
        assert read(preview)[0]['provisional_status'] == 'pending_review'
        review.update(phase_review_status=decision, phase_review_reason='Reviewed acquisition evidence')
        xcpd.tsv(visual, [review])
    if direction == 'PA':
        original = mayo.read_bytes()
        mayo.write_bytes(original + b'\n')
        with pytest.raises(SystemExit):
            run('finalize', '--cohort-complete')
        assert not pointer.exists()
        mayo.write_bytes(original)
    flags = ['--allow-pending'] if decision == 'pending' else []
    run('finalize', '--cohort-complete', *flags)
    master = Path(json.loads(pointer.read_text())['final_qc'])
    row, = read(master)
    assert row['phase_qc_status'] == status and row['final_qc_status'] == expected
    assert row['phase_review_status'] == decision
    assert bool(read(master.with_name('final_included_runs.tsv'))) == (expected == 'include')
    assert bool(read(master.with_name('final_included_sessions.tsv'))) == (expected == 'include')


def test_changed_review_is_not_overwritten(cohort, monkeypatch):
    app, pointer, run = cohort
    run('preview')
    visual = app.hub / 'visual_review.tsv'
    original = type(app).aggregate

    def concurrent_edit(staged, **kwargs):
        rows = original(staged, **kwargs)
        visual.write_text('concurrent human revision')
        return rows

    monkeypatch.setattr(type(app), 'aggregate', concurrent_edit)
    with pytest.raises(SystemExit, match='1'):
        run('finalize', '--cohort-complete', '--allow-pending')
    assert not pointer.exists() and visual.read_text() == 'concurrent human revision'


def test_nondefault_binding_requires_selection_before_preprocessing(tmp_path):
    bindings = tmp_path / '02-bids'
    for name in ('revised-binding', 'binding'):
        receipt = bindings / name / '07.binding-receipt.json'
        receipt.parent.mkdir(parents=True)
        receipt.write_text('{}')
        result = cli('🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/_03_01_imaging.py', tmp_path, 'preprocess', '--dry-run', success=False)
        assert '--binding' in result.stderr and 'non-default' in result.stderr
        assert not (tmp_path / '03-imaging').exists()
