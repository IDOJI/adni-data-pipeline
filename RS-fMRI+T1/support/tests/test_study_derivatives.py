"""Image-ID session publication, scoped downstream mounts and shared output integrity."""
from functools import partial
from importlib import import_module
import json
from pathlib import Path

import pytest

from support.pipeline._xcpd_review import XcpdReview
from support.start import _subject_outputs
from support.start._step_paths import public_output
from test_xcpd_integrated import cfg, p

sha = p.sha


@pytest.fixture
def pub(monkeypatch):
    from support.start import _derivatives as derivatives
    return derivatives.publish


def completed_run(study, epi, extra=None, t1=101):
    sub, ses = 'sub-999S9999', f'ses-EPII{epi}T1I{t1}'
    root = study / '03-imaging' / ses / 'output'
    stem = sub + '_' + ses + '_task-rest'
    files = {
        'dataset_description.json': '{"Name":"demo","DatasetType":"derivative","GeneratedBy":[{"Name":"fMRIPrep","Version":"25.2.7"}]}',
        sub + '.html': f'<img src="{sub}/figures/shared.svg"><img src="{sub}/{ses}/figures/functional.svg">',
        sub + '/figures/shared.svg': 'structural figure ' + ses,
        f'{sub}/{ses}/figures/functional.svg': 'functional figure ' + ses,
        f'{sub}/{ses}/func/{stem}_desc-confounds_timeseries.tsv': 'confounds ' + ses,
        f'{sub}/{ses}/func/{stem}_space-MNI152NLin6Asym_res-2_desc-preproc_bold.nii.gz': 'BOLD ' + ses,
    }
    files.update(extra or {})
    for name, data in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data)
    return sub, ses, root, {name: sha(root / name) for name in files}


def test_repeated_visits_publish_independent_reports_and_mount_exact_pair(tmp_path, pub, cfg):
    runs = [completed_run(tmp_path, image) for image in (201, 202)]
    target = pub(tmp_path, 'fmriprep', runs)
    cfg.update(fmriprep_root=str(target), work_root=str(tmp_path / 'work/xcp_d'), root=str(tmp_path))
    sub = runs[0][0]
    index = (target / (sub + '.html')).read_text()
    for sub, ses, source, hashes in runs:
        mirror = target / 'logs/reports' / sub / ses
        assert f'logs/reports/{sub}/{ses}/{sub}.html' in index
        assert sha(mirror / (sub + '.html')) == hashes[sub + '.html']
        for rel in (f'{sub}/figures/shared.svg', f'{sub}/{ses}/figures/functional.svg'):
            assert sha(mirror / rel) == hashes[rel]
        pair = source.parent
        (pair / 'pair_metadata.json').write_text(json.dumps(dict(subject=sub[4:], execution_session_label=ses[4:])))
        group, = p.input_runs(pair, cfg)
        assert group['ses'] == ses and len(group['bold']) == len(group['confounds']) == 1
        row = {**group, 'source_pair': str(pair)}
        attempt = pair / 'attempt-001'
        command = p.command(cfg, row, attempt, 'test')
        assert str(target) + ':/input:ro' in command
        assert command[command.index('--session-id') + 1] == ses[4:]
        assert str(p.attempt_work(cfg, row, attempt)) + ':/job/work' in command

    assert pub(tmp_path, 'fmriprep', list(reversed(runs))) == target
    (target / sub / 'figures/shared.svg').write_text('modified')
    with pytest.raises(ValueError, match='differ from verified'):
        pub(tmp_path, 'fmriprep', runs)


def test_ambiguous_scientific_outputs_do_not_publish_partial_dataset(tmp_path, pub):
    sources = [completed_run(tmp_path, image, {'sourcedata/atlases/labels.tsv': str(image)}) for image in (201, 202)]
    with pytest.raises(ValueError, match='Conflicting shared derivative'):
        pub(tmp_path, 'xcp_d', sources)
    assert not (tmp_path / 'derivatives/xcp_d').exists()
    assert not (tmp_path / '03-imaging/xcp_d-publication.json').exists()


def test_two_distinct_t1_reconstructions_keep_their_anatomy_and_freesurfer_outputs(tmp_path, pub):
    inputs = []
    for epi, t1 in [(201, 101), (202, 102)]:
        sub, ses = 'sub-999S9999', f'ses-EPII{epi}T1I{t1}'
        stem = f'{sub}_{ses}'
        extra = {f'{sub}/{ses}/anat/{stem}_desc-preproc_T1w.nii.gz': f'anatomy {t1}',
                 f'sourcedata/freesurfer/{stem}/scripts/recon-all.log': f'reconstruction {t1}',
                 'sourcedata/freesurfer/fsaverage/surf/lh.white': 'shared template',
                 'sourcedata/freesurfer/fsaverage5/surf/lh.white': 'shared low-resolution template'}
        inputs.append(completed_run(tmp_path, epi, extra, t1=t1))
    target = pub(tmp_path, 'fmriprep', inputs)
    for sub, ses, _, hashes in inputs:
        stem = f'{sub}_{ses}'
        for name in (f'{sub}/{ses}/anat/{stem}_desc-preproc_T1w.nii.gz',
                     f'sourcedata/freesurfer/{stem}/scripts/recon-all.log'):
            assert sha(target / name) == hashes[name]
    assert not (target / sub / 'anat').exists()


def test_different_pairs_with_same_dates_have_distinct_archives(tmp_path, monkeypatch):
    imaging = import_module('🔴04-preprocessing-fMRIPrep.b-preprocessing.code.internal.sessionwise_preprocessing._03_01_imaging')
    plans = [dict(session_scheme='image_ids', epi_image_id=str(epi), t1_image_id='101',
                  subject='999S9999', ptid='999_S_9999', session=f'EPII{epi}T1I101',
                  date='2001-01-01', epi={'MRI_STUDY_DATE':'2001-01-01'},
                  t1={'MRI_STUDY_DATE':'2001-01-03'}) for epi in (201, 202)]
    monkeypatch.setattr(imaging.inputs, 'verified_plans', lambda receipt, keys: ({}, plans))
    assert imaging.cohort_plans('receipt', None) == plans
    assert [imaging.pair_link(tmp_path, plan).name for plan in plans] == [p['session'] for p in plans]
    plans[0]['session'] = plans[1]['session']
    with pytest.raises(ValueError, match='Session label'):
        imaging.cohort_plans('receipt', None)


def test_seeded_fmriprep_mounts_study_work_and_records_effective_layout(tmp_path):
    from test_seed_policy import LAB, policy, session_config
    cfg = session_config(tmp_path / 'runtime')
    cfg['work_root'] = str(tmp_path / 'study/work')
    session = 'EPII201T1I101'
    case = dict(subject='999S9999', session=session)
    entry = LAB / '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/optional/sessionwise/03_03_run_seeded_session.py'
    argv, work = policy.session_backend(entry).command(cfg, 'fmriprep', case, 'example@sha256:test')
    assert work.is_relative_to(Path(cfg['work_root']) / 'fmriprep')
    assert work.parts[-2:] == ('sub-999S9999', 'ses-' + session)
    assert f'type=bind,src={work},dst=/work' in argv
    assert argv[argv.index('--output-layout') + 1] == 'bids'
    recorded, = (tmp_path / 'runtime/seed_policy/records').glob('fmriprep-*.json')
    assert json.loads(recorded.read_text())['effective_command'] == argv


@pytest.mark.parametrize(('link', 'cache'), [
    ('https://www.templateflow.org', None), ('/home/fmriprep/.cache/templateflow', None),
    ('/templateflow', 'legacy-cache')])
def test_fmriprep_publishes_only_resolvable_template_links(tmp_path, pub, link, cache):
    descriptor = {'Name': 'fMRIPrep', 'DatasetLinks': {'raw': '/data', 'templateflow': link}}
    sub, ses, root, hashes = completed_run(tmp_path, 201, {'dataset_description.json': json.dumps(descriptor)})
    location = tmp_path / cache if cache else None
    data = pub(tmp_path, 'fmriprep', [(sub, ses, root, hashes)],
               dataset_links={'raw': tmp_path / 'bids', 'templateflow': location})
    links = json.loads((data / 'dataset_description.json').read_text())['DatasetLinks']
    assert (data / links['raw']).resolve() == tmp_path / 'bids'
    if cache:
        assert (data / links['templateflow']).resolve() == location
    elif link.startswith('/'):
        assert 'templateflow' not in links
    else:
        assert links['templateflow'] == link
    assert json.loads((root / 'dataset_description.json').read_text()) == descriptor


def test_native_dataset_links_and_filesystem_aliases(tmp_path, pub):
    sub, ses, root, hashes = completed_run(tmp_path, 201, {
        'dataset_description.json': json.dumps({'Name':'fMRIPrep', 'DatasetType':'derivative',
                                                 'DatasetLinks':{'raw':'/data', 'templateflow':'https://example.org'}}),
        'sourcedata/freesurfer/atlas-v1/label.txt': 'verified template'})
    alias = root / 'sourcedata/freesurfer/atlas'
    alias.symlink_to('atlas-v1', target_is_directory=True)
    raw = tmp_path / 'bids'
    data = pub(tmp_path, 'fmriprep', [(sub, ses, root, hashes)],
               dataset_links={'raw':raw, 'templateflow':tmp_path / 'templateflow'})
    links = json.loads((data / 'dataset_description.json').read_text())['DatasetLinks']
    assert (data / links['raw']).resolve() == raw
    assert links['templateflow'] == 'https://example.org'
    native = data / 'logs/reports' / sub / ses / 'dataset_description.json'
    assert sha(native) == hashes['dataset_description.json']
    assert (data / alias.relative_to(root) / 'label.txt').read_text() == 'verified template'
    assert (data / 'logs/reports' / sub / ses / alias.relative_to(root) / 'label.txt').read_text() == 'verified template'


def test_cohort_descriptor_keeps_run_specific_configuration_hashes_in_native_metadata(tmp_path, pub):
    runs = []
    for epi in (201, 202):
        generator = dict(Name='xcp_d', Version='26.2.0', ConfigurationHash=str(epi))
        desc = dict(Name='XCP-D', DatasetType='derivative', GeneratedBy=[generator])
        runs.append(completed_run(tmp_path, epi, {'dataset_description.json':json.dumps(desc)}))
    target = pub(tmp_path, 'xcp_d', runs)
    common = json.loads((target / 'dataset_description.json').read_text())
    assert common['GeneratedBy'] == [dict(Name='xcp_d', Version='26.2.0')]
    for sub, ses, _, hashes in runs:
        native = target / 'logs/reports' / sub / ses / 'dataset_description.json'
        assert sha(native) == hashes['dataset_description.json']


def test_raw_provenance_resolves_across_imported_legacy_names(tmp_path, monkeypatch):
    import hashlib
    lab = Path(__file__).resolve().parents[2]
    from support.start._derivatives import raw_reference
    imaging = tmp_path / '03-imaging'
    plans = []
    for eid in ('201','202'):
        plan = dict(subject='999S9999', session='EPII' + eid + 'T1I101', epi_image_id=eid)
        sub, ses = 'sub-' + plan['subject'], 'ses-' + plan['session']
        runtime = imaging / 'cases' / ('I' + eid) / 'pair/processing/bids' / sub / ses
        for role, folder, suffix in [('epi','func','task-rest_bold'),('t1','anat','T1w')]:
            source = plan[role] = {'BIDS_ROOT':str(tmp_path / 'old-bids')}
            for ext, key in [('.nii.gz','NIFTI'),('.json','JSON')]:
                pth = runtime / folder / (sub + '_' + ses + '_' + suffix + ext)
                pth.parent.mkdir(parents=True, exist_ok=True)
                pth.write_bytes(b'valid')
                source['BIDS_' + key + '_PATH'] = str(tmp_path / 'old-bids' / 'legacy' / (role + ext))
                source[key + '_SHA256'] = hashlib.sha256(b'valid').hexdigest()
        plans.append(plan)
    reference = raw_reference(imaging, plans, persist=True)
    assert reference == imaging / 'raw-reference'
    for plan in plans:
        session = reference / ('sub-' + plan['subject']) / ('ses-' + plan['session'])
        assert session.is_symlink() and len(list(session.glob('*/*'))) == 4
    raw_reference(imaging, plans, persist=False)
    next(session.glob('func/*.json')).write_bytes(b'modified')
    with pytest.raises(ValueError, match='differ from the verified'):
        raw_reference(imaging, plans, persist=False)


@pytest.mark.parametrize('status', ['skipped_insufficient_time','skipped_pre_qc_fail','partial'])
def test_no_empty_publication_or_partial_success(tmp_path, monkeypatch, status):
    from types import SimpleNamespace
    postprocessing = import_module('🔴05-postprocessing-XCP-D.code.internal.xcpd_integrated_qc._04_17_postprocessing')
    stage = tmp_path / '03-imaging'
    pair = stage / 'results/pair'
    runs = pair / 's10/config'
    runs.mkdir(parents=True)
    out = stage / 'processed-pairs.json'
    (pair / 'pair_metadata.json').write_text('{"subject":"999S9999"}')
    row = dict.fromkeys((*p.KEYS, 'pre_xcpd_qc_status', 'xcpd_status', 'xcpd_attempt', 'functional_outputs_valid'))
    row.update(sub='sub-999S9999', ses='ses-EPII201T1I101', xcpd_status=status,
               pre_xcpd_qc_status='pass' if status == 'skipped_insufficient_time' else 'fail')
    pre = runs / 'pre_qc.json'
    pre.write_text(json.dumps(dict(config_id='config',rows=[row])))
    proof = {'status':'postprocessing_complete_final_QC_pending','config_id':'config','runs':[row],
             'subject':'999S9999','evidence':{str(pre.relative_to(pair)):sha(pre)}}
    (runs / 'archive_ready.json').write_text(json.dumps(proof))
    app = SimpleNamespace(stage_dir=lambda pair:runs, config_id='config', merge=lambda rows:rows,
                          cfg={'fmriprep_root':str(tmp_path / 'derivatives/fmriprep')})
    if status == 'partial':
        with pytest.raises(ValueError, match='Incomplete XCP-D'):
            postprocessing.verify_processed(out, [pair], app)
        assert not out.exists()
    else:
        postprocessing.verify_processed(out, [pair], app)
        assert out.is_file()
    assert not (tmp_path / 'derivatives/xcp_d').exists()
    assert not (stage / 'xcp_d-publication.json').exists()


@pytest.fixture
def participant_study(tmp_path):
    # A previously published multi-person study remains readable.
    pre = tmp_path / 'shared-metadata/imaging/Step04B'
    post = pre.with_name('Step05')
    for folder, name in ((pre, 'Prepared visits'), (post, 'Denoised visits')):
        p.save(folder / 'output.json', dict(step=folder.name, public_folder=name))
    p.save(pre.parents[1] / 'step-folders.json', {'Step04B': 'Prepared visits', 'Step05': 'Denoised visits'})
    for name in ('Prepared visits', 'Denoised visits'):
        (tmp_path / name / '999_S_9999').mkdir(parents=True)
    app = XcpdReview()
    app.root = post
    app.config_id = 'synthetic'
    app.cfg = dict(xcpd_version='test', random_seed=7, atlases=['test'])
    handoff = dict(acquisitions=[], skipped=[])
    inputs = dict(plans=[], skipped=[], image_records={})
    results = []
    visits = [
        ('999_S_9999', '201', '101', 'published', 'success'),
        ('999_S_9999', '202', '101', 'published', 'skipped_insufficient_time'),
        ('998_S_8888', '203', '102', 'published', 'skipped_pre_qc_fail'),
        ('998_S_8888', '204', '102', 'held', None),
        ('997_S_7777', '205', '103', 'skipped', None),
    ]
    for ptid, epi, t1, status, outcome in visits:
        session = f'EPII{epi}T1I{t1}'
        identity = dict(ptid=ptid, subject=ptid.replace('_', ''), session=session, epi_image_id=epi, t1_image_id=t1)
        image = public_output(pre) / ptid / 'images' / f'I{epi}.json'
        p.save(image, dict(identity, decision='skipped' if status == 'skipped' else 'preprocess'))
        inputs['image_records'][image.name] = sha(image)
        if status == 'skipped':
            inputs['skipped'].append(identity)
            handoff['skipped'].append(dict(identity, reason='Missing SliceTiming'))
            continue
        inputs['plans'].append(identity)
        case = dict(identity, status=status, sdc='syn')
        handoff['acquisitions'].append(case)
        if status == 'held':
            continue
        pair = pre / 'results' / ptid / session
        target = pre / 'cases' / f'I{epi}' / 'results' / ptid / session
        p.save(target / 'pair_metadata.json', dict(identity, pair_id=session, execution_session_label=session, mt1_image_id=t1))
        pair.parent.mkdir(parents=True, exist_ok=True)
        pair.symlink_to(target, target_is_directory=True)
        artifacts = {}
        for tool in ('mriqc', 'fmriprep'):
            path = pair / tool / 'report.json'
            p.save(path, identity)
            artifacts[f'{tool}/report.json'] = sha(path)
        case.update(pair=str(pair), artifacts_sha256=artifacts, metadata_sha256=sha(pair / 'pair_metadata.json'))
        row = dict(sub='sub-' + ptid.replace('_', ''), ses='ses-' + session, task='task-rest',
                   epi_image_id=epi, mt1_image_id=t1, xcpd_status=outcome)
        stage = app.stage_dir(pair)
        if outcome == 'success':
            attempt = stage / 'runs' / p.run_key(row) / 'attempt-001'
            row['xcpd_attempt'] = str(attempt)
            artifact = attempt / 'derivatives/func/bold.json'
            p.save(artifact, identity)
            p.save(attempt / 'output_manifest.json', {'func/bold.json': sha(artifact)})
        p.save(stage / 'pre_qc.json', dict(rows=[row]))
        p.save(stage / 'archive_ready.json', dict(config_id=app.config_id, runs=[row]))
        results.append((pair, [row]))
    p.save(pre / 'step3-inputs.json', inputs)
    return pre, post, handoff, app, results


@pytest.fixture
def subject_outputs(participant_study):
    pre, post, handoff, app, results = participant_study
    return {
        'Step04B': (pre, partial(_subject_outputs.preprocessing, pre, handoff, {'random_seed': 7})),
        'Step05': (post, partial(_subject_outputs.postprocessing, post, app, results)),
    }


def test_participant_copy_is_independent_of_execution_record(tmp_path):
    source, published = tmp_path / 'internal.json', tmp_path / 'output' / 'public.json'
    source.write_bytes(b'original')
    _subject_outputs._install(source, published)
    assert published.read_bytes() == b'original' and not published.samefile(source)
    published.write_bytes(b'changed')
    assert source.read_bytes() == b'original'
    _subject_outputs._install(source, published)
    assert published.read_bytes() == b'changed'


def test_participant_publication_keeps_visits_and_holds_separate(subject_outputs):
    records = {}
    for step, (folder, publish) in subject_outputs.items():
        publish(persist=True)
        root = public_output(folder)
        subjects = _subject_outputs.verified_subjects(folder)
        assert set(root.iterdir()) == {root / ptid for ptid in subjects}
        records[step] = {}
        for ptid, digest in subjects.items():
            target = root / ptid
            suffix = 'preprocessing' if step == 'Step04B' else 'postprocessing'
            manifest = target / f'{ptid}_{suffix}.json'
            assert list(target.glob('*.json')) == [manifest]
            record = p.load(manifest)
            assert sha(manifest) == digest and record['step'] == step and record['subject'] == ptid
            assert record['settings']['random_seed'] == 7
            assert {name: sha(target / name) for name in record['files_sha256']} == record['files_sha256']
            for path in target.rglob('*.json'):
                if path.name in ('pair_metadata.json', 'report.json', 'bold.json') or path.parent.name == 'images':
                    assert p.load(path)['ptid'] == ptid
            records[step][ptid] = {row['session']: row['status'] for row in record['sessions']}
    assert records['Step04B'] == {
        '999_S_9999': {'EPII201T1I101': 'published', 'EPII202T1I101': 'published'},
        '998_S_8888': {'EPII203T1I102': 'published', 'EPII204T1I102': 'held'},
        '997_S_7777': {'EPII205T1I103': 'skipped'},
    }
    assert records['Step05'] == {
        '999_S_9999': {'EPII201T1I101': 'success', 'EPII202T1I101': 'skipped_insufficient_time'},
        '998_S_8888': {'EPII203T1I102': 'skipped_pre_qc_fail'},
    }
    pre = public_output(subject_outputs['Step04B'][0])
    assert {path.name for path in (pre / '998_S_8888/images').iterdir()} == {'I203.json', 'I204.json'}
    assert not (pre / '998_S_8888/sessions/EPII204T1I102').exists()
    assert not (pre / '997_S_7777/sessions').exists()
    post = public_output(subject_outputs['Step05'][0])
    derivative, = post.glob('*/sessions/*/runs/*/xcp_d/func/bold.json')
    assert derivative.relative_to(post).parts[:3] == ('999_S_9999', 'sessions', 'EPII201T1I101')
    assert not list(pre.rglob('s10')) and not list(post.rglob('fmriprep'))


def test_participant_output_rejects_crossed_subjects_and_sessions(participant_study):
    pre, post, handoff, app, results = participant_study
    first, _, other, _ = handoff['acquisitions']
    first['pair'] = handoff['acquisitions'][1]['pair']
    with pytest.raises(ValueError, match='Preprocessing session mismatch'):
        _subject_outputs.preprocessing(pre, handoff, {}, persist=True)
    first['pair'] = other['pair']
    with pytest.raises(ValueError, match='Preprocessing participant mismatch'):
        _subject_outputs.preprocessing(pre, handoff, {}, persist=True)
    assert not (pre / 'subjects.json').exists()
    pair, rows = results[0]
    for field, value in [('sub', 'sub-998S8888'), ('ses', 'ses-EPII202T1I101')]:
        wrong = dict(rows[0], **{field: value})
        with pytest.raises(ValueError, match='XCP-D participant or session mismatch'):
            _subject_outputs.postprocessing(post, app, [(pair, [wrong])], persist=True)
    assert not list(public_output(post).rglob('*.json'))


@pytest.mark.parametrize('step', ['Step04B', 'Step05'])
def test_participant_publication_verification_and_retry_do_not_write(tmp_path, subject_outputs, step):
    folder, publish = subject_outputs[step]

    def snapshot():
        return {path: (path.lstat().st_mtime_ns, sha(path) if path.is_file() else None)
                for path in tmp_path.rglob('*')}

    before = snapshot()
    with pytest.raises(ValueError):
        publish(persist=False)
    assert snapshot() == before
    publish(persist=True)
    before = snapshot()
    publish(persist=False)
    _subject_outputs.verified_subjects(folder)
    publish(persist=True)
    assert snapshot() == before


@pytest.mark.parametrize('step', ['Step04B', 'Step05'])
@pytest.mark.parametrize('change', ['tampered', 'missing', 'extra', 'empty_session', 'extra_subject', 'wrong_subject'])
def test_participant_publication_rejects_changed_inventory(subject_outputs, step, change):
    folder, publish = subject_outputs[step]
    publish(persist=True)
    root = public_output(folder)
    target = root / '999_S_9999'
    proof = target / 'sessions/EPII201T1I101' / ('pair_metadata.json' if step == 'Step04B' else 'pre_qc.json')
    if change == 'tampered':
        proof.write_text('{}')
    elif change == 'missing':
        proof.rename(folder / 'retained.json')
    elif change == 'extra':
        (target / 'extra.json').write_text('{}')
    elif change == 'empty_session':
        (target / 'sessions/EPII777T1I888').mkdir()
    elif change == 'extra_subject':
        (root / '996_S_6666').mkdir()
    else:
        manifest = _subject_outputs.subject_path(target, step)
        manifest.write_bytes(_subject_outputs.subject_path(root / '998_S_8888', step).read_bytes())
    with pytest.raises(ValueError):
        _subject_outputs.verified_subjects(folder)
    for persist in (False, True):
        with pytest.raises(ValueError):
            publish(persist=persist)


@pytest.mark.parametrize('step, task', [('Step04B', 'preprocessing'), ('Step05', 'postprocessing')])
def test_processing_reuses_legacy_participant_records(subject_outputs, step, task):
    folder, publish = subject_outputs[step]
    publish(persist=True)
    target = public_output(folder) / '999_S_9999'
    current = target / f'999_S_9999_{task}.json'
    legacy = current.rename(target / 'subject.json')
    original = legacy.read_bytes()
    publish(persist=True)
    assert not current.exists() and legacy.read_bytes() == original
    _subject_outputs.verified_subjects(folder)
    current.write_bytes(original)
    with pytest.raises(ValueError, match='Conflicting'):
        _subject_outputs.verified_subjects(folder)
    current.unlink()
    current.symlink_to(legacy)
    with pytest.raises(ValueError, match='Redirected'):
        publish(persist=False)
