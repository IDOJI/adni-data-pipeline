"""Synthetic ZIPs exercise repeat participants independently of the imaging software."""
from hashlib import sha256
import json

import pytest

from support.pipeline._shared import read, sha
from support.start._derivatives import publish
from support.workflow._archive_files import Bundle, FORMAT, SHARED, encoded
from support.workflow._archive_merge import process
from support.workflow._archive_review import capture, relocated_fmriprep_report
from support.workflow._study_archive import pack

SUBJECT = '999_S_9999'
SUB = 'sub-999S9999'


def package(root, epi='200', t1='100', *, subject=SUBJECT, fault='', settings=None):
    root.mkdir()
    sub = 'sub-' + subject.replace('_', '')
    session = f'ses-EPII{epi}T1I{t1}'
    day = '2020-01-01'
    row = dict(subject_id=subject, bids_subject_id=sub, bids_session_id=session, epi_image_id='I' + epi,
               t1_image_id='I' + t1, epi_date=day, t1_date=day, interval_days='0')
    bundle = Bundle(subject, bids_subject=sub, pairs=[row], review=[], images=[], status='BIDS')

    def add(name, content):
        source = root / name
        source.parent.mkdir(parents=True, exist_ok=True)
        raw = content if isinstance(content, bytes) else encoded(content)
        source.write_bytes(raw)
        bundle.add(name, source)
        return sha256(raw).hexdigest()

    add('bids/dataset_description.json', dict(Name='Synthetic', BIDSVersion='1.10.0'))
    if fault not in ('legacy', 'no_batch'):
        profile = {'ProcessingSettings': {'Preprocessing': settings}} if settings else {}
        add('metadata/batch_metadata.json', dict(BatchID=root.name, **profile))
    visit = dict(SessionID=session, BatchID=root.name)
    for role, modality, iid, folder, kind in [('FMRI', 'EPI', epi, 'func', 'task-rest_bold'),
                                              ('T1', 'T1', t1, 'anat', 'T1w')]:
        original = f'{subject}/{modality}/{subject}_{modality}_{day}_I{iid}'
        bids = f'{sub}/{session}/{folder}/{sub}_{session}_{kind}'
        payload = f'synthetic image {iid}'.encode()
        if fault == 'changed_t1' and role == 'T1':
            payload += b' changed'
        digest = add('original/' + original + '.nii.gz', payload)
        add('bids/' + bids + '.nii.gz', payload)
        original_json = add('original/' + original + '.json', {'Modality': 'MR'})
        sidecar = dict(ADNISubjectID=subject, ImageID=iid, StudyDate=day)
        if role == 'FMRI':
            sidecar.update(TaskName='rest', MatchedT1ImageID=t1)
        else:
            sidecar.update(MatchedFMRIImageID=epi)
        if fault == 'sidecar':
            sidecar['ImageID'] = '999'
        bids_json = add('bids/' + bids + '.json', sidecar)
        visit[role] = dict(ImageID=iid, StudyDate=day, OriginalStem=original, BIDSStem=bids,
                           NiftiSHA256=digest, OriginalJSONSHA256=original_json, BIDSJSONSHA256=bids_json)
    if fault == 'hash':
        visit['FMRI']['OriginalJSONSHA256'] = '0' * 64
    if fault == 'batch':
        visit['BatchID'] = 'wrong'
    if fault == 'pair':
        row['epi_date'] = '2021-01-01'
    if fault not in ('missing', 'legacy'):
        add(f'bids/sourcedata/{sub}.json', dict(SubjectID=subject, BIDSSubjectID=sub, Sessions=[visit]))
    add(f'03-imaging/results/{subject}/{session[4:]}/output.tsv', b'output')
    if fault != 'reports':
        add(f'derivatives/fmriprep/{sub}/common.tsv', b'changed' if fault == 'derivative' else b'same')
    if fault == 'forged_index':
        add(f'derivatives/fmriprep/{sub}.html', b'unverified report')
        add(f'derivatives/fmriprep/logs/reports/{sub}/{session}/{sub}.html', b'native report')
    add('evidence/notes.json', dict(source=root.name))
    name, _ = bundle.write(root)
    return root / name


def test_merge_repeated_participant_and_shared_t1(tmp_path):
    first = package(tmp_path / 'Batch_001')
    second = package(tmp_path / 'Batch_002', epi='201')
    duplicate = package(tmp_path / 'Batch_003')
    sources = [first, second, duplicate]
    process(sources)
    dest = tmp_path / 'merged'
    process(sources, dest)
    receipt = json.loads((dest / 'metadata/archive-merge.json').read_text())
    assert (receipt['participants'], receipt['bids_participants'], receipt['pairs']) == (1, 1, 2)
    assert [r['epi_image_id'] for r in read(dest / 'metadata/bids_session_mapping.tsv')] == ['I200', 'I201']
    mapping_path = f'bids/{SUB}/{SUB}_mapping.json'
    raw = (dest / mapping_path).read_bytes()
    assert receipt['files'][mapping_path] == sha256(raw).hexdigest()
    sessions = json.loads(raw)['Sessions']
    assert [(s['SessionID'], s['BatchID']) for s in sessions] == [
        ('ses-EPII200T1I100', 'Batch_001'), ('ses-EPII201T1I100', 'Batch_002')]
    originals = list((dest / 'original' / SUBJECT / 'T1').glob('*.nii.gz'))
    assert len(originals) == 1
    images = list((dest / 'bids' / SUB).glob('*/anat/*.nii.gz'))
    assert len(images) == 2 and all(not p.samefile(originals[0]) for p in images)
    assert len(list((dest / '03-imaging/results' / SUBJECT).glob('*/output.tsv'))) == 2
    for n, source in enumerate(sources, 1):
        record = dest / 'archive-records' / f'batch-{n:04d}' / SUBJECT
        for name in (f'bids/sourcedata/{SUB}.json', 'metadata/batch_metadata.json', 'evidence/notes.json'):
            assert (record / name).read_bytes() == (source.parent / name).read_bytes()


@pytest.mark.parametrize('fault', ['hash', 'batch', 'pair', 'sidecar', 'no_batch', 'forged_index'])
def test_inconsistent_metadata_is_rejected_before_publication(tmp_path, fault):
    source = package(tmp_path / 'Batch_001', fault=fault)
    with pytest.raises(ValueError):
        process([source])
    with pytest.raises(ValueError):
        process([source], tmp_path / 'merged')
    assert not (tmp_path / 'merged').exists()


@pytest.mark.parametrize('options', [
    dict(t1='101'), dict(epi='201', fault='changed_t1'), dict(epi='201', fault='derivative'),
    dict(epi='201', fault='missing'), dict(epi='201', fault='legacy'), dict(epi='201', subject='999_S_9998'),
])
def test_conflicting_identity_or_payload_aborts_merge(tmp_path, options):
    first = package(tmp_path / 'Batch_001')
    second = package(tmp_path / 'Batch_002', **options)
    for sources in ([first, second], [second, first]):
        with pytest.raises(ValueError):
            process(sources)
        with pytest.raises(ValueError):
            process(sources, tmp_path / 'merged')
        assert not (tmp_path / 'merged').exists()


def indexed_package(source, *, shared_id, index_id, policy=None):
    root = source.parent
    shared = Bundle(SHARED, subjects=[SUBJECT], policy=policy)
    info = root / 'batch_metadata.json'
    info.write_bytes(encoded(dict(BatchID=shared_id)))
    shared.add('evidence/batch_metadata.json', info)
    name, record = shared.write(root)
    archives = {name: record, source.name: dict(sha256=sha256(source.read_bytes()).hexdigest())}
    workbook = root / 'processing_master.xlsx'
    workbook.write_bytes(b'placeholder')
    info.write_bytes(encoded(dict(BatchID=index_id)))
    index = dict(format=FORMAT, archives=archives, workbook_sha256=sha256(workbook.read_bytes()).hexdigest(),
                 batch_sha256=sha256(info.read_bytes()).hexdigest())
    (root / 'archive-index.json').write_bytes(encoded(index))
    return root


@pytest.mark.parametrize('shared_id,index_id', [('B', 'B'), ('B', 'A'), ('A', 'B')])
def test_shared_batch_must_match_participant_and_index(tmp_path, shared_id, index_id):
    root = indexed_package(package(tmp_path / 'A'), shared_id=shared_id, index_id=index_id)
    with pytest.raises(ValueError, match='batch metadata disagree'):
        process([root])
    with pytest.raises(ValueError, match='batch metadata disagree'):
        process([root], tmp_path / 'merged')
    assert not (tmp_path / 'merged').exists()


def test_policy_conflict_stops_verify_and_merge(tmp_path):
    sources = [indexed_package(package(tmp_path / name, epi=epi), shared_id=name, index_id=name,
                               policy={'random_seed': seed}) for name, epi, seed in [('A', '200', 1), ('B', '201', 2)]]
    with pytest.raises(ValueError, match='different processing or QC policies'):
        process(sources)
    with pytest.raises(ValueError, match='different processing or QC policies'):
        process(sources, tmp_path / 'merged')
    assert not (tmp_path / 'merged').exists()


def test_merge_published_derivative_reports(tmp_path):
    sources = []
    for epi in ('200', '201'):
        study = package(tmp_path / epi, epi, fault='reports').parent
        ses = f'ses-EPII{epi}T1I100'
        for tool in ('fmriprep', 'xcp_d'):
            native = study / 'native' / tool
            content = {f'{SUB}.html': f'<html>{ses}</html>', 'logs/CITATION.md': epi,
                       f'{SUB}/figures/shared.svg': epi, f'{SUB}/{ses}/func/data.tsv': epi,
                       'dataset_description.json': json.dumps(dict(Name=tool, BIDSVersion='1.10.0'))}
            for name, value in content.items():
                path = native / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(value)
            hashes = {k: sha256(v.encode()).hexdigest() for k, v in content.items()}
            publish(study, tool, [(SUB, ses, native, hashes)])
        archive = tmp_path / f'archive-{epi}'
        pack(study, archive, original=study / 'original')
        sources.append(archive)
    process(sources)
    dest = tmp_path / 'merged'
    process(sources, dest)
    for tool in ('fmriprep', 'xcp_d'):
        base = dest / 'derivatives' / tool
        index = (base / f'{SUB}.html').read_text()
        for n, epi in enumerate(('200', '201'), 1):
            ses = f'ses-EPII{epi}T1I100'
            mirror = base / 'logs/reports' / SUB / ses
            assert index.count(f'logs/reports/{SUB}/{ses}/{SUB}.html') == 1
            assert (mirror / f'{SUB}.html').read_text() == f'<html>{ses}</html>'
            assert (mirror / SUB / 'figures/shared.svg').read_text() == epi
            assert (mirror / SUB / ses / 'func/data.tsv').read_text() == epi
            records = dest / 'archive-records' / f'batch-{n:04d}'
            assert (records / SUBJECT / 'derivatives' / tool / f'{SUB}.html').read_text().count(ses) == 2
            assert (records / SHARED / 'derivatives' / tool / 'logs/CITATION.md').read_text() == epi


@pytest.mark.parametrize('mirror', [False, True])
def test_relocate_fmriprep_report_with_frozen_hash(tmp_path, mirror):
    ses = 'ses-EPII200T1I100'
    report = tmp_path / 'fmriprep' / f'{SUB}.html'
    report.parent.mkdir()
    report.write_text('native report')
    path = f'/old/derivatives/fmriprep/logs/reports/{SUB}/{ses}/{SUB}.html' if mirror else f'/old/fmriprep/{SUB}.html'
    source = dict(sub=SUB, ses=ses, fmriprep_report=path, input_files={path: sha256(report.read_bytes()).hexdigest()})
    assert relocated_fmriprep_report(tmp_path, source) == str(report)
    report.write_text('changed')
    with pytest.raises(ValueError, match='changed'):
        relocated_fmriprep_report(tmp_path, source)


def test_capture_binds_frozen_preprocessing_artifacts(tmp_path, monkeypatch):
    from test_analysis_export import study_fixture
    from support.pipeline import _preprocessed_pairs
    from support.start import _imaging
    from support.workflow._study_archive import tree

    study = tmp_path / 'study'
    ses = 'ses-EPII200T1I100'
    day = '2020-01-01'
    plan = dict(ptid=SUBJECT, subject=SUB[4:], session=ses[4:], epi_image_id='200', t1_image_id='100',
                date=day, t1_date=day)
    study_fixture(tmp_path, approved=False, study=study, plan=plan)
    folder = study / '03-imaging'
    pair = folder / 'results' / SUBJECT / ses[4:]
    bids = package(tmp_path / 'Batch', fault='reports').parent / 'bids'
    for role, kind in [('epi', 'func'), ('t1', 'anat')]:
        image, = (bids / SUB / ses / kind).glob('*.nii.gz')
        sidecar = image.with_suffix('').with_suffix('.json')
        plan[role] = dict(BIDS_ROOT=str(bids), BIDS_NIFTI_PATH=str(image), BIDS_JSON_PATH=str(sidecar),
                          NIFTI_SHA256=sha(image), JSON_SHA256=sha(sidecar))
    monkeypatch.setattr(_imaging, 'phase_checks', lambda *_: {(SUB, ses): ('200', '100', {})})
    monkeypatch.setattr(_imaging, 'cohort_inputs', lambda *_: (None, [plan]))
    monkeypatch.setattr('support.pipeline._session_mapping.session_index', lambda *_: {
        (SUB, ses): dict(epi_image_id='I200', t1_image_id='I100', epi_date=day, t1_date=day)})
    bundle = Bundle(SUBJECT, bids_subject=SUB, pairs=[dict(bids_session_id=ses)], review=[])
    shared = Bundle(SHARED)
    frozen = {str(path.relative_to(pair)): sha(path) for tool in ('mriqc', 'fmriprep')
              for path in (pair / tool).rglob('*') if path.is_file()}
    handoff = dict(preprocessing_sha256='0' * 64, cohort_sha256='1' * 64,
                   acquisitions=[dict(status='published', pair=str(pair), artifacts_sha256=frozen,
                                      metadata_sha256=sha(pair / 'pair_metadata.json'))])
    (folder / 'preprocessed-pairs.json').write_bytes(encoded(handoff))
    monkeypatch.setattr(_preprocessed_pairs, 'handoff_evidence', lambda *_args, **_kwargs: handoff)
    capture(folder, {SUBJECT: bundle}, shared, {SUBJECT: bids}, {})
    prefix = pair.relative_to(study)
    assert all(bundle.expected[str(prefix / name)] == digest for name, digest in frozen.items())
    assert shared.expected['evidence/03-imaging/preprocessed-pairs.json'] == sha(folder / 'preprocessed-pairs.json')
    # Simulate a file replacement after verification but before the ZIP inventory is collected.
    stats, = pair.glob('fmriprep/sourcedata/freesurfer/*/stats/aseg.stats')
    stats.write_text('replaced stats')
    tree(bundle, pair, prefix, allowed=study)
    tree(bundle, bids / SUB, 'bids/' + SUB, allowed=bids)
    with pytest.raises(ValueError, match='changed: .*aseg.stats'):
        bundle.write(tmp_path)


@pytest.mark.parametrize('change', [dict(random_seed=42), dict(images={'mriqc': 'changed'}),
                                     dict(resources={'omp_nthreads': 2}), dict(output_spaces=['other'])])
def test_incompatible_processing_profiles_are_rejected(tmp_path, change):
    prep = dict(random_seed=1123, images={'mriqc': 'pinned'}, output_spaces=['native'],
                resources={'cpus': 2, 'omp_nthreads': 1})
    a = package(tmp_path / 'Batch_A', settings=prep)
    b = package(tmp_path / 'Batch_B', epi='201', settings={**prep, **change})
    with pytest.raises(ValueError, match='Incompatible processing settings'):
        process([a, b], tmp_path / 'conflict')
    assert not (tmp_path / 'conflict').exists()
    c = package(tmp_path / 'Batch_C', epi='202',
                settings=dict(prep, resources={'cpus': 6, 'omp_nthreads': 1}))
    process([a, c], tmp_path / 'merged')
