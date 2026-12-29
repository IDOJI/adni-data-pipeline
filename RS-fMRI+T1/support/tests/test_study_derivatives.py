"""Image-ID session publication, scoped downstream mounts and shared output integrity."""
from importlib import import_module
import json
from pathlib import Path

import pytest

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
    imaging = import_module('🔴04-preprocessing-fMRIPrep.b-preprocessing.code.sessionwise_preprocessing._03_01_imaging')
    plans = [dict(session_scheme='image_ids', epi_image_id=str(epi), t1_image_id='101',
                  subject='999S9999', ptid='999_S_9999', session=f'EPII{epi}T1I101',
                  date='2001-01-01', epi={'MRI_STUDY_DATE':'2001-01-01'},
                  t1={'MRI_STUDY_DATE':'2001-01-03'}) for epi in (201, 202)]
    monkeypatch.setattr(imaging.binding, 'verified_plans', lambda receipt, keys: ({}, plans))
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
    entry = LAB / '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/_03_03_run_seeded_session.py'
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
    postprocessing = import_module('🔴05-postprocessing-XCP-D.code.xcpd_integrated_qc._04_17_postprocessing')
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
