"""Exercise the beginner terminal entry points using private temporary synthetic studies."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
import json
import os
import re
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import time
from threading import Barrier
from types import SimpleNamespace

import pytest
import yaml

from test_bids_binding import fixture as make_bids
from test_clinical_validation import fixture as clinical_fixture
from test_image_selection import collection
from test_protocol_source import checkout as protocol_checkout
from test_source_qc import spine, quality, write
from test_fc_harmonization import archive, config, profile
from support.pipeline._shared import read, sha
from support.start import _imaging as common
from support.start._study import LAB, PIPELINE, STEP2_DIR, STEP3_DIR


@pytest.fixture
def imaging():
    return import_module('🔴04-preprocessing-fMRIPrep.b-preprocessing.code.internal.sessionwise_preprocessing._03_01_imaging')


@pytest.fixture
def postprocessing():
    return import_module('🔴05-postprocessing-XCP-D.code.internal.xcpd_integrated_qc._04_17_postprocessing')


@pytest.mark.parametrize('already_running', [True, False])
def test_docker_readiness_only_launches_when_needed(monkeypatch, already_running):
    calls = []
    results = [0] if already_running else [1, 0, 1, 0]

    def command(argv, **kwargs):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, results.pop(0), 'linux' if argv[0] == 'docker' else '', '')

    monkeypatch.setattr(common.subprocess, 'run', command)
    monkeypatch.setattr(common, 'sys', SimpleNamespace(platform='darwin'))
    monkeypatch.setattr(common, 'time', SimpleNamespace(monotonic=lambda: 0, sleep=lambda delay: None))
    common.ensure_docker_ready()
    probe = ['docker', 'info', '--format', '{{.OSType}}']
    launch = ['/usr/bin/open', '-g', '-j', '-b', 'com.docker.docker']
    assert calls == ([probe] if already_running else [probe, launch, probe, probe])


def test_docker_start_times_out_and_reports_last_engine_error(monkeypatch):
    clock = 0

    def sleep(seconds):
        nonlocal clock
        clock += seconds

    def command(argv, **kwargs):
        if argv[0] == 'docker':
            return subprocess.CompletedProcess(argv, 1, '', 'Docker engine is unavailable')
        return subprocess.CompletedProcess(argv, 0, '', '')

    monkeypatch.setattr(common.subprocess, 'run', command)
    monkeypatch.setattr(common, 'sys', SimpleNamespace(platform='darwin'))
    monkeypatch.setattr(common, 'time', SimpleNamespace(monotonic=lambda: clock, sleep=sleep))
    with pytest.raises(ValueError, match='180 seconds.*Docker engine is unavailable'):
        common.ensure_docker_ready()
    assert clock == 180


def test_imaging_requires_linux_containers(monkeypatch):
    def command(argv, **kwargs):
        assert argv[:2] == ['docker', 'info']
        return subprocess.CompletedProcess(argv, 0, 'windows', '')

    monkeypatch.setattr(common.subprocess, 'run', command)
    with pytest.raises(ValueError, match='running Linux containers'):
        common.ensure_docker_ready()


def test_imaging_checks_docker_before_creating_processing_settings(imaging, monkeypatch, tmp_path):
    monkeypatch.setattr(common, 'sys', SimpleNamespace(platform='darwin'))
    monkeypatch.setattr(imaging, 'cohort_plans', lambda receipt, pairs, bids: [])
    monkeypatch.setattr(imaging, 'template', lambda name: {})
    (tmp_path / 'receipt.json').write_text('{}')
    (tmp_path / 'license.txt').touch()
    args = SimpleNamespace(binding=tmp_path / 'receipt.json', study=tmp_path, pairs=None,
                           bids=None, templateflow=None, license=None)

    def command(argv, **kwargs):
        if argv[0] == 'docker':
            return subprocess.CompletedProcess(argv, 1, '', 'Engine is stopped')
        assert argv[0] == '/usr/bin/open'
        return subprocess.CompletedProcess(argv, 1, '', 'Docker Desktop is missing')

    monkeypatch.setattr(common.subprocess, 'run', command)
    with pytest.raises(ValueError, match='Could not start Docker: Docker Desktop is missing'):
        imaging.preprocess(args, tmp_path)
    assert not (tmp_path / 'preprocessing.yaml').exists()


@pytest.mark.parametrize('custom_cache', [False, True])
def test_imaging_split_keeps_independent_resource_settings(imaging, postprocessing, monkeypatch, tmp_path, custom_cache):
    xcpd = import_module('🔴05-postprocessing-XCP-D.code.optional.xcpd_integrated_qc.04_01_seeded_xcpd')

    folder = tmp_path / '03-imaging'
    folder.mkdir()
    (tmp_path / 'license.txt').touch()
    receipt = tmp_path / 'binding.json'
    receipt.write_text('{}')
    args = SimpleNamespace(study=tmp_path, binding=receipt, templateflow=None, license=None, pairs=None,
                           bids=None, max_cpus=6, max_memory_gib=20, max_jobs=None, jobs=2, dry_run=False)
    plan = dict(epi_key='synthetic', epi_image_id='1', ptid='001_S_0001', date='2000-01-01',
                subject='ADNI001S0001', session='01',
                epi={'MRI_STUDY_DATE': '2000-01-01'}, t1={'MRI_STUDY_DATE': '2000-01-01'})
    link = imaging.pair_link(folder, plan)
    cfgs = []
    monkeypatch.setattr(imaging, 'cohort_plans', lambda *a, **kw: [plan])
    monkeypatch.setattr(imaging, 'ensure_docker_ready', lambda: None)
    def allocate(stage, folder, pending, *, fixed_resources, **kw):
        cfgs.append((stage, fixed_resources, pending, kw.get('jobs')))
        return dict(cpus_per_job=kw['max_cpus'], memory_gib_per_job=kw['max_memory_gib'], concurrent_jobs=1)
    monkeypatch.setattr(imaging, 'allocate_stage', allocate)
    monkeypatch.setattr(postprocessing, 'allocate_stage', allocate)
    monkeypatch.setattr(postprocessing, 'ensure_docker_ready', lambda: None)
    batch = imaging.template('local_batch.seeded.example.json')
    images = dict(zip(batch['preprocessing_template']['images'].values(), batch['pinned_images'].values()))
    monkeypatch.setattr(imaging.gate, 'backend', lambda: SimpleNamespace(image_record=lambda tag: dict(resolved=images[tag])))
    allocated = []
    def dispatch(stage, folder, items, allocation, worker, **kw):
        allocated.append((stage, len(items)))
        if stage == 'postprocess':
            for item in items:
                worker(item)
    monkeypatch.setattr(imaging, 'run_jobs', dispatch)
    monkeypatch.setattr(postprocessing, 'run_jobs', dispatch)
    for stage in (imaging, postprocessing):
        monkeypatch.setattr(stage, 'verified_handoff', lambda *a, **kw: {'pairs': [str(link)]})

    cache = tmp_path / ('separate cache' if custom_cache else 'templateflow')
    imaging.preprocess(args, folder)
    assert not (tmp_path / 'templateflow').exists()
    prep = yaml.safe_load((folder / 'preprocessing.yaml').read_text())
    assert 'source_templateflow' not in prep
    assert prep['resources'] == dict(
        cpus=6, omp_nthreads=1, docker_memory='20g', workflow_memory_mb=15360)
    assert not (folder / 'xcpd.json').exists()
    assert not (folder / 'processed-pairs.json').exists()

    rows = [{'candidate': True, 'id': i} for i in range(3)]
    hub = tmp_path / 'xcpd-hub'
    hub.mkdir()
    app = SimpleNamespace(pairs=lambda: [link], prepare=lambda pair: rows, aggregate=lambda: None, hub=hub,
                          run_one=lambda row: (hub / 'pilot_success.json').touch(), mark_ready=lambda *a: True,
                          latest=lambda row: (None, None), stage_dir=lambda pair: hub, attempt_root=lambda row: hub, config_id='cfg')
    monkeypatch.setattr(xcpd, 'Pipeline', lambda cfg: app)
    commands = []
    monkeypatch.setattr(postprocessing.subprocess, 'run', lambda argv, **kw: commands.append(argv[-1]))
    monkeypatch.setattr(postprocessing, 'verify_processed', lambda *a: (1, Counter(success=3)))
    args.max_cpus, args.max_memory_gib = 4, 12
    args.templateflow = cache if custom_cache else None
    args.dry_run = True
    monkeypatch.setattr(postprocessing, 'preview', lambda *_: None)
    postprocessing.postprocess(args, folder)
    assert not cache.exists() and not (folder / 'xcpd.json').exists()
    args.dry_run = False
    postprocessing.postprocess(args, folder)
    assert cache.is_dir() and json.loads((folder / 'xcpd.json').read_text())['templateflow'] == str(cache)
    args.templateflow = None  # Reuse the persisted XCP-D location on retry.
    assert commands == ['preflight', 'collect']
    assert allocated == [('preprocess', 1), ('postprocess', 1), ('postprocess', 2)]
    assert json.loads((folder / 'xcpd.json').read_text())['resources'] == dict(
        cpus=4, omp_nthreads=1, docker_memory='12g', mem_mb=9216)
    postprocessing.postprocess(args, folder)
    assert cfgs == [('preprocess', None, 1, 2), ('postprocess', None, 1, None), ('postprocess', None, 1, None),
                    ('postprocess', dict(cpus=4, omp_nthreads=1, docker_memory='12g', mem_mb=9216), 1, None)]


@pytest.mark.parametrize(('legacy', 't1_date', 'date_code'), [
    (True, '2000-01-01', '20000101'), (False, '2000-01-01', '20000101'),
    (False, '1999-12-22', '19991222')],
    ids=['frozen-source-visit', 'paired-same-day', 'independent-dates-in-publication'])
def test_handoff_validates_every_acquisition_before_xcpd(imaging, tmp_path, monkeypatch, legacy, t1_date, date_code):
    folder = tmp_path / '03-imaging'
    folder.mkdir()
    common = imaging.template('local_batch.seeded.example.json')
    prep = common['preprocessing_template']
    (folder / 'preprocessing.yaml').write_text(yaml.safe_dump(prep))
    plans = []
    for n in (1, 2):
        plans.append(dict(subject=f'ADNI001S000{n}', session='01', ptid=f'001_S_000{n}', date='2000-01-01',
                          epi_image_id=str(n), t1_image_id=str(n + 10), epi_key=f'key{n}',
                          epi={'NIFTI_SHA256':'bold', 'JSON_SHA256':'bold_json', 'MRI_STUDY_DATE':'2000-01-01'},
                          t1={'NIFTI_SHA256':'t1w', 'JSON_SHA256':'t1w_json', 'MRI_STUDY_DATE':t1_date}))
    pp = imaging.settings(folder / 'plans.json', plans)
    receipt = imaging.settings(folder / 'binding.json', {'outputs': {'plans': {'path': pp, 'sha256': sha(pp)}}})
    imaging.settings(folder / 'cohort.json', dict(receipt=receipt, sha256=sha(receipt), epi_keys=[p['epi_key'] for p in plans]))

    for index, plan in enumerate(plans):
        case = imaging.case_path(folder, plan)
        runtime = case / 'pair/processing'
        intake = runtime / 'results/step5/intake_decisions.tsv'
        intake.parent.mkdir(parents=True)
        sub = plan['subject']
        new_session = 'EPI20000101T1W' + date_code
        assert imaging.case_session(case, plan) == new_session
        ses = plan['session'] if legacy else new_session
        intake.write_text(f"sub\tses\tstrict_upstream_eligible\nsub-{sub}\tses-{ses}\t{index == 0}\n")
        cfg = {**prep, 'binding_receipt': str(receipt), 'binding_receipt_sha256': sha(receipt),
               'runtime': str(runtime), 'epi_key': plan['epi_key'],
               'runs': [dict(subject=sub, session=ses, ptid=plan['ptid'], bold_image_id=plan['epi_image_id'],
                             t1_image_id=plan['t1_image_id'])]}
        if not legacy:
            cfg['execution_session_scheme'] = imaging.gate.PAIRED_SESSION_SCHEME
        (case / 'pair/verified-config.yaml').write_text(yaml.safe_dump(cfg))
        assert runtime / 'work/fmriprep/test' / ('sub-' + sub) / ('ses-' + ses) in imaging.preprocess_storage(folder, plan, 'test')
        if index:
            continue
        artifacts = dict(mriqc=['func/a_bold.json','anat/a_T1w.json','a_bold.html','a_T1w.html'],
                         fmriprep=['func/a_desc-preproc_bold.nii.gz','func/a_desc-confounds_timeseries.tsv',
                                   'anat/a_desc-preproc_T1w.nii.gz', f'sub-{sub}.html'])
        paths = imaging.gate.backend().paths_for(cfg, cfg['runs'][0])
        for stage in artifacts:
            for filename in artifacts[stage]:
                dest = runtime / 'derivatives' / stage / filename
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text('original')
            log = runtime / 'logs' / f'01_{stage}_sub-{sub}_ses-{ses}'
            log.mkdir(parents=True)
            source = log / 'runner_source.py'
            source.write_text('frozen')
            identity = dict(started_at='start', runner_sha256=sha(source),
                            image=dict(resolved=common['pinned_images'][stage]))
            inputs = {str(p.relative_to(runtime / 'bids')): key for key, p in paths.items()}
            imaging.settings(log / 'run.json', dict(**identity, input_before=inputs, input_after=inputs,
                input_unchanged=True, config=cfg, status='execution_completed_QC_required', exit_code=0,
                case=dict(ptid=plan['ptid'], session=ses, bold_image_id=plan['epi_image_id'])))
        # Exercise naming downstream of verification without authorizing a cross-date pair in the binding gate.
        monkeypatch.setattr(imaging.gate, 'dispatch', lambda *args: None)
        monkeypatch.setattr(imaging.gate.binding, 'verify_plan', lambda *args: plan)
        target = imaging.publish_verified_pair(case)
        pair = imaging.pair_link(folder, plan)
        assert pair.name == target.name == 'EPI_20000101_MT1_' + date_code
        pair.parent.mkdir(parents=True)
        pair.symlink_to(target, target_is_directory=True)
        meta = json.loads((target / 'pair_metadata.json').read_text())
        assert (meta['pair_id'], meta['epi_date'], meta['mt1_date'], meta['execution_session_label']) == (
            pair.name, '2000-01-01', t1_date, ses)
    assert not (folder / 'preprocessed-pairs.json').exists()
    verified = imaging.verified_handoff(folder, persist=False)
    assert [case['status'] for case in verified['acquisitions']] == ['published', 'held']
    assert [case['session'] for case in verified['acquisitions']] == [ses, ses]
    assert not (folder / 'preprocessed-pairs.json').exists()
    imaging.verified_handoff(folder)
    assert imaging.verified_handoff(folder) == verified
    exported_bold = pair / 'fmriprep/func/a_desc-preproc_bold.nii.gz'
    exported_bold.write_text('tampered')
    with pytest.raises(ValueError, match='Preprocessing evidence changed'):
        imaging.verified_handoff(folder)
    (folder / 'preprocessed-pairs.json').unlink()
    with pytest.raises(ValueError, match='differ from the completed runtime'):
        imaging.verified_handoff(folder)
    assert not (folder / 'processed-pairs.json').exists()


@pytest.fixture
def bound_session(tmp_path, imaging):
    """One Image ID pair with the same binding and settings used by Step 4B."""
    from test_image_selection import selection, setup

    binding, path, _, _, _ = make_bids(tmp_path, session='EPII200T1I100')
    opts, selection_path, _ = setup(tmp_path)
    selection.run(selection_path)
    selected = Path(opts['output_dir'])
    binding.update(images=str(selected / selection.NAMES['candidates']),
                   epi_manifest=str(selected / selection.NAMES['epi']),
                   pairing_receipt=str(selected / selection.NAMES['receipt']))
    path.write_text(json.dumps(binding))
    bind = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code.internal.bids_identity._02_26_bind_pairs')
    bind.run(path)
    receipt = Path(binding['output_dir']) / bind.NAMES['receipt']
    plan, = imaging.cohort_plans(receipt, None)
    folder = tmp_path / '03-imaging'
    folder.mkdir()
    return folder, receipt, plan


@pytest.mark.parametrize('started, expected', [(False, 12), (True, 17)])
def test_step4b_retry_after_memory_wait(bound_session, imaging, monkeypatch, started, expected):
    from support.workflow import _imaging_scheduler as scheduler
    from test_imaging_scheduler import snapshot

    folder, receipt, plan = bound_session
    study = folder.parent
    license_file = study / 'license.txt'
    license_file.touch()
    batch = imaging.template('local_batch.seeded.example.json')
    images = dict(zip(batch['preprocessing_template']['images'].values(), batch['pinned_images'].values()))
    monkeypatch.setattr(imaging, 'ensure_docker_ready', lambda: None)
    monkeypatch.setattr(imaging.gate, 'backend', lambda: SimpleNamespace(image_record=lambda tag: dict(resolved=images[tag])))
    monkeypatch.setattr(scheduler, 'registry', lambda: study / 'leases')
    snap = snapshot(folder, cpus=12, gib=23)
    snap['host_available_memory'] = expected * scheduler.GIB
    monkeypatch.setattr(scheduler.resources, 'probe', lambda *args: snap)
    monkeypatch.setattr(imaging, 'verified_handoff', lambda root: {'pairs': []})
    prep = batch['preprocessing_template']
    prep.update(freesurfer_license=str(license_file), work_root=str(study / 'work'),
                epi_correction='off', slice_timing_correction='on')
    prep['resources'].update(cpus=12, docker_memory='17g', workflow_memory_mb=17 * 768)
    config = folder / 'preprocessing.yaml'
    config.write_text(yaml.safe_dump(prep))
    imaging.settings(folder / 'cohort.json', dict(receipt=str(receipt), sha256=sha(receipt), epi_keys=[plan['epi_key']]))
    schedule = folder / 'resources/preprocess-schedule.jsonl'
    schedule.parent.mkdir()
    scheduler.note(schedule, event='admission', available_slots=0, active_jobs=0, pending_jobs=1,
                   limiting_factors=['memory'])
    if started:
        common.case_path(folder, plan).mkdir(parents=True)
    args = SimpleNamespace(study=study, binding=receipt, bids=None, pairs=None, license=None,
                           epi_correction='off', dry_run=True)
    original = config.read_bytes()
    imaging.preprocess(args, folder)
    assert config.read_bytes() == original

    def worker(*args, **kwargs):
        saved = yaml.safe_load(config.read_text())
        assert saved['resources']['docker_memory'] == f'{expected}g'
        assert saved['resources']['workflow_memory_mb'] == expected * 768
        assert saved['epi_correction'] == 'off' and saved['slice_timing_correction'] == 'on'
        return None

    monkeypatch.setattr(imaging, 'run_case', worker)
    args.dry_run = False
    imaging.preprocess(args, folder)
    if started:
        assert config.read_bytes() == original
    assert not scheduler.inspect_leases()


@pytest.mark.parametrize('outcome', ['published', 'held', 'failed', 'dry-run'])
def test_step4b_terminal_reports_verified_outcomes(bound_session, imaging, monkeypatch, capsys, outcome):
    pytest.importorskip('rich')
    folder, receipt, plan = bound_session
    study = folder.parent
    (study / 'license.txt').touch()
    batch = imaging.template('local_batch.seeded.example.json')
    images = dict(zip(batch['preprocessing_template']['images'].values(), batch['pinned_images'].values()))
    monkeypatch.setattr(imaging, 'ensure_docker_ready', lambda: None)
    monkeypatch.setattr(imaging.gate, 'backend', lambda: SimpleNamespace(image_record=lambda tag: dict(resolved=images[tag])))
    monkeypatch.setattr(imaging, 'allocate_stage', lambda *a, **kw: dict(
        memory_gib_per_job=8, cpus_per_job=2, concurrent_jobs=1))

    def dispatch(stage, root, items, allocation, worker, *, progress, **kw):
        assert outcome != 'dry-run'
        progress(0, 1, 0, 0, 1)
        worker(items[0])
        progress(1, 1, int(outcome != 'held'), int(outcome == 'held'), 0)

    def run_case(plan, *args, notify=None, **kw):
        for phase in ('intake', 'mriqc', 'fmriprep', 'verify'):
            notify(phase)
        return None if outcome == 'held' else 'synthetic'

    def verify(root):
        if outcome == 'failed':
            raise ValueError('Invalid published evidence')
        return {'pairs': [] if outcome == 'held' else [str(root / 'results')]}

    monkeypatch.setattr(imaging, 'run_jobs', dispatch)
    monkeypatch.setattr(imaging, 'run_case', run_case)
    monkeypatch.setattr(imaging, 'verified_handoff', verify)
    entry = LAB / '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py'
    flags = ['--dry-run'] if outcome == 'dry-run' else []
    monkeypatch.setattr(sys, 'argv', [str(entry), str(study), '--binding', str(receipt), *flags])
    monkeypatch.setattr(sys.stdout, 'isatty', lambda: True)
    monkeypatch.setenv('TERM', 'xterm-256color')
    monkeypatch.setenv('COLUMNS', '60')
    if outcome == 'failed':
        with pytest.raises(SystemExit) as exc:
            runpy.run_path(str(entry), run_name='__main__')
        assert exc.value.code == 1
    else:
        runpy.run_path(str(entry), run_name='__main__')
    text = capsys.readouterr().out
    plain = re.sub(r'\x1b\[[0-9;]*m', '', text)
    compact = re.sub(r'\s+', '', plain)
    assert 'ADNI Pipeline | Step 4B' in plain and re.sub(r'\s+', '', str(receipt)) in compact
    assert 'Participant' in plain and plan['ptid'] in plain
    for label, image in [('BOLD', 'epi'), ('T1w', 't1')]:
        assert label in plain
        assert re.sub(r'\s+', '', plan[image]['BIDS_NIFTI_PATH']) in compact
    if outcome == 'published':
        for phase in ('Waiting for resources', 'Preparing inputs', 'MRIQC', 'fMRIPrep', 'Verifying results'):
            assert re.sub(r'\s+', '', phase) in compact
        assert text.index('1/1 sessions (100%)') < text.index('case evidence verified') < text.index('Success')
        assert 'Saved to' in text
    else:
        assert 'Success' not in text and 'Saved to' not in text
        assert {'held': 'All sessions held', 'failed': 'Failed', 'dry-run': 'Resource plan only'}[outcome] in text


@pytest.mark.parametrize('flags,scope', [
    ([], None), (['--cleanup-work'], 'all'), (['--cleanup-fmriprep-work'], 'fmriprep'),
    (['--cleanup-work', '--dry-run'], None), (['--cleanup-fmriprep-work', '--dry-run'], None),
])
def test_preprocess_cleanup_cli(bound_session, imaging, monkeypatch, flags, scope):
    folder, receipt, plan = bound_session
    study = folder.parent
    (study / 'license.txt').touch()
    batch = imaging.template('local_batch.seeded.example.json')
    images = dict(zip(batch['preprocessing_template']['images'].values(), batch['pinned_images'].values()))
    monkeypatch.setattr(imaging, 'ensure_docker_ready', lambda: None)
    monkeypatch.setattr(imaging.gate, 'backend', lambda: SimpleNamespace(image_record=lambda tag: dict(resolved=images[tag])))
    monkeypatch.setattr(imaging, 'allocate_stage', lambda *a, **kw: dict(memory_gib_per_job=8, cpus_per_job=2))
    commands = []
    monkeypatch.setattr(imaging, 'subprocess', SimpleNamespace(run=lambda command, **kw: commands.append(command)))
    def dispatch(stage, root, items, allocation, worker, *, prepare_first, **kw):
        prepare_first(allocation)
        worker(items[0])

    monkeypatch.setattr(imaging, 'run_jobs', dispatch)
    monkeypatch.setattr(imaging, 'verified_handoff', lambda root: {'pairs': []})
    entry = LAB / '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py'
    monkeypatch.setattr(sys, 'argv', [str(entry), str(study), '--binding', str(receipt), *flags])
    runpy.run_path(str(entry), run_name='__main__')
    assert not (study / 'templateflow').exists()
    if '--dry-run' in flags:
        assert not commands and not (folder / 'preprocessing.yaml').exists()
    else:
        command, = commands
        assert command[1:3] == ['-m', '🔴04-preprocessing-fMRIPrep.b-preprocessing.code.internal.sessionwise_preprocessing._03_01_imaging']
        assert command[6:] == (['--cleanup-work', scope] if scope else [])
        assert 'cleanup_work' not in yaml.safe_load((folder / 'preprocessing.yaml').read_text())


def test_preprocess_rejects_conflicting_cleanup_options(tmp_path, monkeypatch, capsys):
    entry = LAB / '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py'
    monkeypatch.setattr(sys, 'argv', [str(entry), str(tmp_path), '--cleanup-fmriprep-work', '--cleanup-work'])
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(entry), run_name='__main__')
    assert exc.value.code == 2 and 'not allowed with argument' in capsys.readouterr().err
    assert not (tmp_path / '03-imaging').exists()


@pytest.mark.parametrize('scenario,scope', [('keep', None)] + [
    (scenario, scope) for scope in ('fmriprep', 'all')
    for scenario in ('clean', 'held', 'failed', 'redirected', 'mismatch', 'linked-output')
])
def test_session_work_cleanup_after_publication(bound_session, tmp_path, imaging, postprocessing,
                                                monkeypatch, capsys, scenario, scope):
    from support.workflow import _compute_slots

    folder, receipt, plan = bound_session
    imaging.settings(folder / 'cohort.json', dict(receipt=receipt, sha256=sha(receipt), epi_keys=[plan['epi_key']]))
    batch = imaging.template('local_batch.seeded.example.json')
    prep = batch['preprocessing_template']
    prep['work_root'] = str(tmp_path / 'work')
    config = folder / 'preprocessing.yaml'
    config.write_text(yaml.safe_dump(prep))
    runtime = folder / 'cases/I200/pair/processing'
    work = tmp_path / 'work'
    session = Path('fixed-seed-v1/sub-999S9999/ses-EPII200T1I100')
    caches = [work / stage / session for stage in ('mriqc', 'fmriprep')]
    if scenario == 'redirected':
        work.mkdir()
        (tmp_path / 'external').mkdir()
        (work / 'fmriprep').symlink_to(tmp_path / 'external', target_is_directory=True)
    other = [work / 'xcp_d' / session, caches[1].with_name('ses-EPII201T1I100')]
    for directory in other:
        directory.mkdir(parents=True)
        (directory / 'keep').touch()

    def intake(cfg):
        dest = runtime / 'results/step5/intake_decisions.tsv'
        dest.parent.mkdir(parents=True)
        dest.write_text('sub\tses\tstrict_upstream_eligible\n'
                        f"sub-999S9999\tses-EPII200T1I100\t{scenario != 'held'}\n")

    def docker(command, **kwargs):
        stage = 'mriqc' if batch['pinned_images']['mriqc'] in command else 'fmriprep'
        cache = work / stage / session
        (cache / 'scratch').write_text('temporary')
        output = runtime / 'derivatives' / stage
        if stage == 'mriqc':
            names = ['a_T1w.json', 'a_bold.json', 'a_T1w.html', 'a_bold.html']
        else:
            assert (caches[0] / 'scratch').exists()
            if scenario == 'failed':
                return SimpleNamespace(returncode=1)
            if scenario == 'mismatch':
                (cache / '.cache-signature.json').write_text('{}')
            if scenario == 'linked-output':
                (output / 'linked').symlink_to(cache / 'scratch')
            names = ['a_desc-preproc_bold.nii.gz', 'a_desc-confounds_timeseries.tsv',
                     'a_desc-preproc_T1w.nii.gz', 'sub-999S9999.html', 'dataset_description.json']
        for name in names:
            (output / name).write_text('{}')
        return SimpleNamespace(returncode=0)

    # Use the real seeded command, cache signature, execution logs and pair publisher.
    def list_containers(command, **kwargs):
        assert command == ['docker', 'ps', '--format', '{{.Names}}']
        return ''

    monkeypatch.setattr(_compute_slots, 'subprocess', SimpleNamespace(check_output=list_containers))
    monkeypatch.setattr(imaging.imaging_resources, 'docker_versions', lambda: dict(engine='synthetic'))
    backend = imaging.gate.backend()
    images = dict(zip(prep['images'].values(), batch['pinned_images'].values()))
    monkeypatch.setattr(imaging.gate.base, 'backend', lambda: backend)
    monkeypatch.setattr(backend, 'intake', intake)
    monkeypatch.setattr(backend._backend, 'image_record', lambda tag: dict(resolved=images[tag]))
    monkeypatch.setattr(backend._backend, 'inspect_protocol', lambda root: dict(upstream_commit='synthetic'))
    monkeypatch.setattr(backend._backend, 'refresh_safely', lambda root: None)
    backend.subprocess = SimpleNamespace(run=docker, STDOUT=-2)
    if scenario == 'failed':
        with pytest.raises(RuntimeError, match='Execution failed'):
            imaging.publish_case(plan, folder, receipt, config, cleanup_work=scope)
        assert all((path / 'scratch').exists() for path in caches)
        assert not imaging.pair_link(folder, plan).exists()
        return
    if scenario == 'held':
        for cache in caches:
            cache.mkdir(parents=True)
            (cache / 'scratch').touch()
    if scenario == 'linked-output':
        with pytest.raises(ValueError, match='Redirected derivative file'):
            imaging.publish_case(plan, folder, receipt, config, cleanup_work=scope)
        assert all((path / 'scratch').is_file() for path in caches)
        assert not (folder / 'preprocessed-pairs.json').exists()
        return
    imaging.publish_case(plan, folder, receipt, config, cleanup_work=scope)
    assert all((path / 'keep').exists() for path in other)
    assert not (folder / 'preprocessed-pairs.json').exists()
    if scenario == 'held':
        assert all((path / 'scratch').exists() for path in caches)
        assert not imaging.pair_link(folder, plan).exists()
        return
    if scenario == 'clean':
        assert not caches[1].exists()
        if scope == 'fmriprep':
            assert (caches[0] / 'scratch').read_text() == 'temporary'
        else:
            assert not caches[0].exists()
    else:
        assert all((path / 'scratch').exists() for path in caches)
        if scenario != 'keep':
            assert 'work cleanup incomplete' in capsys.readouterr().err
    verified = imaging.verified_handoff(folder)
    assert verified['acquisitions'][0]['status'] == 'published'
    assert imaging.pending_preprocessing(folder, [plan]) == []
    assert imaging.verified_handoff(folder) == verified
    if scenario in ('clean', 'keep'):
        assert postprocessing.verified_handoff(folder) == verified


def test_xcpd_checks_step4b_path_before_registering_output(tmp_path):
    from support.start._step_paths import register_step, step_path

    entry = '🔴05-postprocessing-XCP-D/code/04_00_postprocess.py'
    source = register_step(tmp_path, 'Step04B', tmp_path / 'Preprocessed scans')
    output = tmp_path / 'Denoised scans'
    result = cli(entry, tmp_path, '--preprocessing-dir', tmp_path / 'Other scans',
                 '--step-dir', output, success=False)
    assert '--preprocessing-dir' in result.stderr and str(source) in result.stderr
    assert not output.exists() and step_path(tmp_path, 'Step05') != output

    result = cli(entry, tmp_path, '--preprocessing-dir', source, '--step-dir', output,
                 '--dry-run', success=False)
    assert str(source / 'preprocessed-pairs.json') in result.stderr
    assert not output.exists()


@pytest.mark.parametrize('flags, slots, first', [
    ([], 3, 'success'), (['--max-jobs', '2'], 2, 'success'),
    (['--max-jobs', '2'], 2, 'skipped_insufficient_time'), ([], 3, 'failed'),
])
def test_step5_shares_slots_across_participants(tmp_path, postprocessing, monkeypatch, capsys, flags, slots, first):
    from threading import Lock
    from support.start._step_paths import processing_subject, register_processing
    from support.workflow import _imaging_scheduler as scheduler
    from test_imaging_scheduler import snapshot

    study = tmp_path / 'Study with spaces'
    study.mkdir()
    license_file = study / 'license.txt'
    license_file.touch()
    output = study / 'XCP-D output'
    participants = [f'999_S_{i:04d}' for i in range(1, 5)]
    for i, ptid in enumerate(participants):
        with processing_subject(ptid):
            source = register_processing(study, 'Step04B')
        pair = source / 'results' / ptid / f'EPII20{i}T1I10{i}'
        pair.mkdir(parents=True)
        postprocessing.settings(pair / 'pair_metadata.json', dict(
            ptid=ptid, pair_id=pair.name, subject=ptid.replace('_', ''), execution_session_label=pair.name,
            epi_image_id=f'20{i}', mt1_image_id=f'10{i}'))
        postprocessing.settings(source / 'preprocessed-pairs.json', dict(pairs=[str(pair)]))
        postprocessing.settings(source / 'preprocessing.yaml', dict(freesurfer_license=license_file))

    xcpd = import_module('🔴05-postprocessing-XCP-D.code.optional.xcpd_integrated_qc.04_01_seeded_xcpd')
    monkeypatch.setattr(postprocessing, 'verified_handoff', lambda root: xcpd.load(root / 'preprocessed-pairs.json'))
    monkeypatch.setattr(postprocessing, 'ensure_docker_ready', lambda: None)
    monkeypatch.setattr(postprocessing, 'subprocess', SimpleNamespace(run=lambda *a, **kw: None, DEVNULL=subprocess.DEVNULL))
    monkeypatch.setattr(xcpd._backend, 'inspect_protocol', lambda root: dict(repository_commit='synthetic'))
    monkeypatch.setattr(xcpd.Pipeline, 'aggregate', lambda self: None)
    monkeypatch.setattr(scheduler, 'registry', lambda: tmp_path / 'leases')
    monkeypatch.setattr(scheduler, 'POLL_SECONDS', .01)
    monkeypatch.setattr(scheduler.resources, 'probe', lambda *a: snapshot(study, cpus=12, gib=48))
    entry = LAB / '🔴05-postprocessing-XCP-D/code/04_00_postprocess.py'
    argv = [str(entry), str(study), '--step-dir', str(output), *flags]
    monkeypatch.setattr(sys, 'argv', [*argv, '--dry-run'])
    runpy.run_path(str(entry), run_name='__main__')
    plan = json.loads(capsys.readouterr().out)['resources']
    assert (plan['concurrent_jobs'], plan['available_jobs']) == (slots, 1)
    assert not output.exists() and not (study / 'templateflow').exists()

    active, finished = set(), set()
    lock = Lock()
    overlap = Barrier(slots, timeout=5)

    def prepare(app, pair):
        meta = xcpd.load(pair / 'pair_metadata.json')
        row = dict.fromkeys(xcpd.KEYS, '')
        row.update(candidate=True, pre_xcpd_qc_status='pass', config_id=app.config_id, source_pair=str(pair),
                   sub='sub-' + meta['subject'], ses='ses-' + pair.name, task='task-rest', ptid=meta['ptid'],
                   epi_image_id=pair.name[4:7], mt1_image_id=pair.name[-3:])
        xcpd.save(app.stage_dir(pair) / 'pre_qc.json', dict(config_id=app.config_id, rows=[row]))
        return [row]

    def execute(app, row):
        ptid = row['ptid']
        assert app.root == output / ptid / '.execution/Step05'
        assert app.cfg['resources']['cpus'] == 12 // slots
        assert app.cfg['resources']['docker_memory'] == f'{36 // slots}g'
        with lock:
            assert ptid not in active | finished
            active.add(ptid)
            assert len(active) <= slots
            pilot = not finished
            if pilot:
                assert len(active) == 1
            must_overlap = len(finished) == (2 if first == 'skipped_insufficient_time' else 1)
        if must_overlap:
            overlap.wait()
        attempt, _ = app.plan_attempt(row)
        if pilot and first != 'success':
            xcpd.save(attempt / 'execution.json', dict(status=first, config_id=app.config_id, row=row))
            xcpd.save(attempt / 'output_validation.json', dict(xcpd_status=first, functional_outputs_valid=False))
            xcpd.save(attempt / 'duration_gate.json', dict(status=first))
            with lock:
                active.remove(ptid)
                finished.add(ptid)
            return first
        report = attempt / 'derivatives' / 'report.html'
        report.parent.mkdir(parents=True)
        report.write_text(ptid)
        xcpd.save(attempt / 'execution.json', dict(status='success', config_id=app.config_id, row=row,
                                                   exit_code=0, input_unchanged=True))
        xcpd.save(attempt / 'output_manifest.json', {report.name: sha(report)})
        xcpd.save(attempt / 'output_validation.json', dict(xcpd_status='success', functional_outputs_valid=True))
        (app.hub / 'pilot_success.json').touch()
        with lock:
            active.remove(ptid)
            finished.add(ptid)
        return 'success'

    monkeypatch.setattr(xcpd.Pipeline, 'prepare', prepare)
    monkeypatch.setattr(xcpd.Pipeline, 'run_one', execute)
    monkeypatch.setattr(sys, 'argv', argv)
    if first == 'failed':
        with pytest.raises(SystemExit) as exc:
            runpy.run_path(str(entry), run_name='__main__')
        assert exc.value.code == 1 and 'pilot awaits validation' in capsys.readouterr().err
        assert finished == {participants[0]} and not scheduler.inspect_leases()
        assert not list(output.glob('*/.execution/Step05/processed-pairs.json'))
        return
    runpy.run_path(str(entry), run_name='__main__')
    assert finished == set(participants) and not scheduler.inspect_leases()
    for ptid in participants:
        folder = output / ptid
        receipt = xcpd.load(folder / '.execution/Step05/processed-pairs.json')
        assert [Path(p).parent.name for p in receipt['pairs']] == [ptid]
        if ptid == participants[0] and first == 'skipped_insufficient_time':
            assert not list(folder.glob('sessions/*/runs/*/xcp_d'))
            continue
        report, = folder.glob('sessions/*/runs/*/xcp_d/report.html')
        assert report.read_text() == ptid
    runpy.run_path(str(entry), run_name='__main__')
    assert not scheduler.inspect_leases()


@pytest.mark.parametrize('flag', ['--cleanup', '--cleanup-xcpd'])
def test_xcpd_cleanup_requires_explicit_option(tmp_path, monkeypatch, capsys, flag):
    entry = LAB / '🔴05-postprocessing-XCP-D/code/04_00_postprocess.py'
    monkeypatch.setattr(sys, 'argv', [str(entry), str(tmp_path), '--dry-run', flag])
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(entry), run_name='__main__')
    assert exc.value.code == 2 and 'unrecognized arguments' in capsys.readouterr().err
    assert not (tmp_path / '03-imaging').exists()


@pytest.mark.parametrize('scenario,rich', [
    ('keep', True), ('dry-run', True), ('skipped_insufficient_time', True),
    ('corrupt', True), ('all-held', True),
    *[(scenario, False) for scenario in (
        'keep', 'clean', 'legacy', 'dry-run', 'redirected', 'mount-mismatch', 'linked-output', 'corrupt',
        'failed', 'partial', 'skipped_insufficient_time', 'existing-work', 'prepared', 'running', 'different-attempt',
    )],
])
def test_xcpd_work_cleanup_cli(postprocessing, tmp_path, monkeypatch, capsys, scenario, rich):
    if rich:
        pytest.importorskip('rich')
        monkeypatch.setattr(sys.stdout, 'isatty', lambda: True)
        monkeypatch.setenv('TERM', 'xterm-256color')
    xcpd = import_module('🔴05-postprocessing-XCP-D.code.optional.xcpd_integrated_qc.04_01_seeded_xcpd')
    folder = tmp_path / '03-imaging'
    folder.mkdir()
    license_file = tmp_path / 'license.txt'
    license_file.touch()
    postprocessing.settings(folder / 'preprocessing.yaml', dict(freesurfer_license=license_file))
    pairs = []
    for epi in (201, 202):
        pair = folder / 'results/999_S_9999' / f'EPII{epi}T1I101'
        target = folder / f'cases/I{epi}/results' / pair.parent.name / pair.name
        target.mkdir(parents=True)
        pair.parent.mkdir(parents=True, exist_ok=True)
        pair.symlink_to(target, target_is_directory=True)
        postprocessing.settings(pair / 'pair_metadata.json', dict(subject='999S9999', execution_session_label=pair.name))
        pairs.append(pair)
    handoff = dict(pairs=list(map(str, pairs)))
    if scenario != 'legacy':
        handoff['fmriprep_root'] = str(tmp_path / 'derivatives/fmriprep')
    keep = [tmp_path / name / 'keep' for name in (
        'work/fmriprep', 'work/xcp_d/other', 'templateflow', '03-imaging/postprocessing/cache')]
    for marker in keep:
        marker.parent.mkdir(parents=True)
        marker.touch()
    work = []
    clean_first = scenario in ('clean', 'legacy', 'failed', 'partial', 'skipped_insufficient_time')

    def prepare(app, pair):
        row = dict.fromkeys(xcpd.KEYS, '')
        bold = pair / 'fmriprep/func/synthetic_bold.nii.gz'
        confounds = pair / 'fmriprep/func/synthetic_confounds.tsv'
        bold.parent.mkdir(parents=True, exist_ok=True)
        bold.touch()
        confounds.touch()
        row.update(candidate=True, pre_xcpd_qc_status='pass', config_id=app.config_id, source_pair=str(pair),
                   sub='sub-999S9999', ses='ses-' + pair.name, task='task-rest', ptid='999_S_9999',
                   epi_image_id=pair.name[4:7], mt1_image_id='101',
                   source_bold_file=str(bold), source_confounds_file=str(confounds))
        if scenario == 'all-held':
            row.update(candidate=False, pre_xcpd_qc_status='fail', pre_xcpd_reason='synthetic hold',
                       ptid='999_S_9999', epi_image_id=pair.name[4:7], mt1_image_id='101')
        xcpd.save(app.stage_dir(pair) / 'pre_qc.json', dict(config_id=app.config_id, rows=[row]))
        if scenario in ('existing-work', 'prepared', 'running'):
            attempt, _ = app.plan_attempt(row)
            if scenario == 'existing-work':
                old = xcpd.attempt_work(app.cfg, row, attempt) / 'old-cache'
                old.parent.mkdir(parents=True)
                old.touch()
                keep.append(old)
            else:
                xcpd.save(attempt / 'execution.json', dict(status=scenario, config_id=app.config_id, row=row))
        return [row]

    def execute(app, row):
        if callable(getattr(app, 'observe', None)):
            app.observe(row, 'container')
            app.observe(row, 'validate')
        # Use the seeded Docker command and the actual per-pair report, receipt and publication code.
        if work:
            assert work[0].exists() != clean_first
            assert not (folder / 'processed-pairs.json').exists()
        attempt, name = app.plan_attempt(row)
        if scenario in ('prepared', 'running'):
            attempt, _ = app.latest(row)
        elif scenario == 'different-attempt':
            attempt = attempt.with_name('attempt-002')
        output = attempt / 'derivatives'
        output.mkdir(parents=True)
        path = xcpd.attempt_work(app.cfg, row, attempt)
        path.mkdir(parents=True, exist_ok=True)
        if scenario == 'redirected':
            external = path.with_name('external')
            path.rename(external)
            path.symlink_to(external, target_is_directory=True)
        work.append(path)
        (path / 'scratch').write_text('temporary')
        command = xcpd.command(app.cfg, row, attempt, name)
        if len(work) == 2 and scenario in ('failed', 'partial', 'skipped_insufficient_time'):
            xcpd.save(attempt / 'execution.json', dict(status=scenario, config_id=app.config_id, row=row))
            xcpd.save(attempt / 'output_validation.json', dict(xcpd_status=scenario, functional_outputs_valid=False))
            xcpd.save(attempt / 'duration_gate.json', dict(status=scenario))
            return scenario
        if scenario == 'mount-mismatch':
            command[command.index(f'{path}:/job/work')] = '/other:/job/work'
        xcpd.save(attempt / 'execution.json', dict(status='success', config_id=app.config_id, row=row,
                  command=command, exit_code=0, input_unchanged=True))
        xcpd.save(attempt / 'output_validation.json', dict(xcpd_status='success', functional_outputs_valid=True))
        (output / 'dataset_description.json').write_text('{"Name":"synthetic"}')
        report = output / (row['sub'] + '.html')
        if scenario == 'linked-output':
            report.symlink_to(path / 'scratch')
        else:
            report.write_text('report')
        xcpd.save(attempt / 'output_manifest.json', {p.name: sha(p) for p in output.iterdir()})
        if scenario == 'corrupt':
            report.write_text('changed')
        (app.hub / 'pilot_success.json').touch()
        return 'success'

    monkeypatch.setattr(postprocessing, 'verified_handoff', lambda *a, **kw: handoff)
    monkeypatch.setattr(postprocessing, 'ensure_docker_ready', lambda: None)
    monkeypatch.setattr(postprocessing, 'allocate_stage', lambda *a, **kw: dict(
        memory_gib_per_job=8, cpus_per_job=2, concurrent_jobs=1))
    monkeypatch.setattr(postprocessing, 'subprocess', SimpleNamespace(run=lambda *a, **kw: None, DEVNULL=subprocess.DEVNULL))

    def dispatch(stage, root, items, plan, worker, *, progress, **kw):
        if progress:
            progress(0, len(items), 0, 0, 1)
        results = list(map(worker, items))
        if progress:
            progress(len(items), len(items), results.count('success'), results.count('skipped_insufficient_time'), 0)
        return results

    monkeypatch.setattr(postprocessing, 'run_jobs', dispatch)
    monkeypatch.setattr(xcpd._backend, 'inspect_protocol', lambda root: dict(repository_commit='synthetic'))
    monkeypatch.setattr(xcpd.Pipeline, 'prepare', prepare)
    monkeypatch.setattr(xcpd.Pipeline, 'run_one', execute)
    monkeypatch.setattr(xcpd.Pipeline, 'aggregate', lambda self: None)
    entry = LAB / '🔴05-postprocessing-XCP-D/code/04_00_postprocess.py'
    flags = [] if scenario == 'keep' else ['--cleanup-xcpd-work']
    if scenario == 'dry-run':
        flags.append('--dry-run')
    monkeypatch.setattr(sys, 'argv', [str(entry), str(tmp_path), *flags])
    if scenario in ('failed', 'partial'):
        with pytest.raises(SystemExit) as exc:
            runpy.run_path(str(entry), run_name='__main__')
        assert exc.value.code == 1 and 'XCP-D or QC is incomplete' in capsys.readouterr().err
        assert not work[0].exists() and (work[1] / 'scratch').exists()
        assert not (folder / 'processed-pairs.json').exists()
        return
    if scenario == 'corrupt':
        with pytest.raises(SystemExit) as exc:
            runpy.run_path(str(entry), run_name='__main__')
        result = capsys.readouterr()
        assert exc.value.code == 1 and 'Final output missing or changed' in result.err + result.out
        if rich:
            assert 'Failed' in result.out and 'Success' not in result.out and 'Saved to' not in result.out
        assert (work[0] / 'scratch').is_file() and not (folder / 'processed-pairs.json').exists()
        return
    runpy.run_path(str(entry), run_name='__main__')
    assert all(marker.is_file() for marker in keep)
    if rich:
        text = capsys.readouterr().out
        assert 'ADNI Pipeline | Step 05' in text
        if scenario not in ('dry-run', 'all-held'):
            plain = re.sub(r'\x1b\[[0-9;]*m', '', text)
            compact = re.sub(r'\s+', '', plain)
            for label in ('Participant', '999_S_9999', 'Workspace', 'Work folder', 'Results',
                          'XCP-D', 'Validating outputs'):
                assert re.sub(r'\s+', '', label) in compact
            for pair in pairs:
                for name in ('synthetic_bold.nii.gz', 'synthetic_confounds.tsv'):
                    path = pair / 'fmriprep/func' / name
                    assert re.sub(r'\s+', '', str(path)) in compact
        if scenario in ('dry-run', 'all-held'):
            assert 'Success' not in text and 'Saved to' not in text
        else:
            assert text.index('1/2 runs (50%)') < text.index('2/2 runs (100%)') < text.index('QC records verified')
            assert text.index('QC records verified') < text.index('Success')
            assert 'visual_review.tsv' in text and 'processed-pairs.json' in text
            assert str(tmp_path / 'derivatives/xcp_d') in text
            if scenario == 'skipped_insufficient_time':
                assert 'Insufficient time 1' in text and 'Completed    1' in text
    if scenario == 'all-held':
        assert 'Pre-QC held 2' in text and 'All runs skipped' in text
        assert 'Derivatives' not in text
        assert not work and not (tmp_path / 'derivatives/xcp_d').exists()
        return
    if scenario == 'dry-run':
        if rich:
            assert 'Resource plan only' in text
        assert not work and not (folder / 'xcpd.json').exists()
        return
    assert len(work) == 2
    expected_work = [not clean_first, scenario not in ('clean', 'legacy')]
    assert [path.exists() for path in work] == expected_work
    if scenario in ('redirected', 'mount-mismatch', 'linked-output', 'different-attempt'):
        assert 'XCP-D work cleanup incomplete' in capsys.readouterr().err
    assert 'cleanup_xcpd_work' not in xcpd.load(folder / 'xcpd.json')
    assert xcpd.load(folder / 'processed-pairs.json')['pairs'] == handoff['pairs']
    assert all((pair / 'qc_report.html').is_file() for pair in pairs)
    if scenario != 'legacy':
        assert (tmp_path / 'derivatives/xcp_d/sub-999S9999.html').is_file()
    # Resuming with the flag verifies the completed cohort without retroactive cleanup.
    monkeypatch.setattr(sys, 'argv', [str(entry), str(tmp_path), '--cleanup-xcpd-work'])
    runpy.run_path(str(entry), run_name='__main__')
    if rich:
        text = capsys.readouterr().out
        assert 'QC records verified' in text and 'Success' in text and 'Running XCP-D' not in text
    assert [path.exists() for path in work] == expected_work


@pytest.mark.parametrize('last_status', ['success', 'skipped_insufficient_time', 'partial'])
def test_xcpd_cleanup_waits_for_all_session_workers(postprocessing, monkeypatch, tmp_path, last_status):
    pair = tmp_path / 'pair'
    rows = [dict(source_pair=str(pair), run=n) for n in range(4)]
    pending = rows[1:]  # Run zero succeeded on a previous invocation.
    events = []
    barrier = Barrier(2)

    def run(row):
        if row['run'] > 1:
            barrier.wait(timeout=10)
        return last_status if row['run'] == 3 else 'success'

    def mark_ready(target, session):
        assert target == pair and session == rows
        events.append('ready')
        return True

    def verify(app, target):
        assert target == pair
        events.append('verified')
        return rows

    def cleanup(app, target, completed, verified):
        assert target == pair and verified == rows
        events.append(sorted(row['run'] for row, attempt, work in completed))

    monkeypatch.setattr(postprocessing, 'verified_xcpd_rows', verify)
    monkeypatch.setattr(postprocessing, 'cleanup_xcpd_work', cleanup)
    app = SimpleNamespace(mark_ready=mark_ready, cfg={}, latest=lambda row: (None, None),
                          plan_attempt=lambda row: (pair / str(row['run']) / 'attempt-001', 'job'))
    worker = postprocessing.xcpd_cleanup_worker(app, [(pair, rows)], pending, run)
    assert worker(pending.pop(0)) == 'success' and not events
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(worker, pending)) == ['success', last_status]
    if last_status == 'partial':
        assert not events
    else:
        assert events == ['ready', 'verified', [1, 2, 3] if last_status == 'success' else [1, 2]]


def test_completed_postprocessing_uses_frozen_id_across_checkouts(imaging, tmp_path):
    from support.pipeline import _xcpd_review as xcpd

    cfg = imaging.template('xcpd_linc.seeded.example.json')
    cfg.update(root=str(tmp_path), verified_case_archives=True)
    config = imaging.settings(tmp_path / 'xcpd.json', cfg)
    identity = dict(cfg, repo=str(tmp_path / 'removed-checkout/pipeline'))
    config_id = identity['run_id'] + '-' + xcpd.digest(identity)[:12]
    hub = tmp_path / 'postprocessing' / config_id
    hub.mkdir(parents=True)
    snapshot = imaging.settings(hub / 'configuration.json', dict(identity, _config_id=config_id))
    imaging.settings(tmp_path / 'processed-pairs.json', dict(config_id=config_id, pairs=[]))
    app = xcpd.XcpdReview.completed_study(config)
    assert app.config_id == config_id
    assert app.cfg['repo'] == str(PIPELINE.resolve())
    assert list(hub.parent.iterdir()) == [hub]
    data = json.loads(snapshot.read_text())
    data['fd_threshold'] = 0.1
    snapshot.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='frozen study'):
        xcpd.XcpdReview.completed_study(config)


def test_preprocess_storage_resolves_redirected_work_mounts(imaging, tmp_path):
    plan = dict(epi_image_id='1', subject='ADNI001S0001', session='01', ptid='001_S_0001',
                epi={'MRI_STUDY_DATE': '2000-01-01'}, t1={'MRI_STUDY_DATE': '2000-01-01'})
    work = imaging.case_path(tmp_path, plan) / 'pair/processing/work'
    work.mkdir(parents=True)
    external = tmp_path / 'external-work'
    external.mkdir()
    (work / 'fmriprep').symlink_to(external, target_is_directory=True)
    assert external / 'fixed/sub-ADNI001S0001/ses-EPI20000101T1W20000101' in imaging.preprocess_storage(tmp_path, plan, 'fixed')
    external.rmdir()
    with pytest.raises(ValueError, match='Writable mount is unavailable'):
        imaging.preprocess_storage(tmp_path, plan, 'fixed')


@pytest.mark.parametrize('kernel,endpoint,service', [
    ('linux', 'unix:///var/run/docker.sock', ['start', 'docker.service']),
    ('linux', 'unix:///run/user/1000/docker.sock', ['--user', 'start', 'docker.service']),
    ('linux', 'unix:///home/user/.docker/desktop/docker.sock', ['--user', 'start', 'docker-desktop']),
    ('microsoft-standard-WSL2', None, None),
])
def test_docker_launch_selects_engine_for_linux_or_wsl(monkeypatch, kernel, endpoint, service):
    monkeypatch.setattr(common, 'sys', SimpleNamespace(platform='linux'))
    monkeypatch.setattr(common.platform, 'release', lambda: kernel)
    monkeypatch.setattr(common.shutil, 'which', lambda name: name)
    monkeypatch.delenv('DOCKER_HOST', raising=False)
    monkeypatch.delenv('DOCKER_CONTEXT', raising=False)

    def inspect(argv, **kwargs):
        assert argv[:3] == ['docker', 'context', 'inspect'] and endpoint is not None
        return subprocess.CompletedProcess(argv, 0, endpoint, '')

    monkeypatch.setattr(common.subprocess, 'run', inspect)
    expected = (['docker.exe', 'desktop', 'start', '--detach'] if service is None else
                ['systemctl', '--no-ask-password', '--no-block', *service])
    assert common.docker_start_command() == expected


@pytest.mark.parametrize('platform_name', sorted({'linux', sys.platform}))
def test_publishes_complete_pair_and_preserves_internal_links(tmp_path, monkeypatch, imaging, platform_name):
    publish_pairs = import_module('🔴04-preprocessing-fMRIPrep.b-preprocessing.code.optional.sessionwise.03_06_publish_pairs')

    monkeypatch.setattr(publish_pairs, 'sys', SimpleNamespace(platform=platform_name))
    sub = 'ADNI999S9999'
    attempt = tmp_path / 'runs' / sub
    metadata = dict(status='execution_completed_QC_required', exit_code=0, input_unchanged=True,
                    started_at='2020-01-01', runner_sha256='synthetic')
    case = dict(subject=sub, ptid='999_S_9999', pair_id='EPI_20200101_MT1_20200101',
                epi_date='2020-01-01', mt1_date='2020-01-01', execution_session_label='20200101',
                epi_image_id='200', mt1_image_id='100', target=str(tmp_path / 'results' / 'pair'))
    target = Path(case['target'])
    for stage in ('mriqc', 'fmriprep'):
        logs = attempt / 'logs' / f'20200101_{stage}_sub-{sub}_ses-20200101'
        logs.mkdir(parents=True)
        (logs / 'run.json').write_text(json.dumps(metadata))
    source = attempt / 'derivatives'
    (source / 'mriqc').mkdir(parents=True)
    (source / 'mriqc' / 'report.html').write_text('mriqc')
    with pytest.raises(ValueError, match='Missing completed output directory'):
        publish_pairs.publish(tmp_path, [case])
    assert not target.exists() and not list(target.parent.glob('.staging-*'))

    external = tmp_path / 'external-fmriprep'
    external.mkdir()
    (source / 'fmriprep').symlink_to(external, target_is_directory=True)
    (source / 'fmriprep' / 'asset.txt').write_text('figure')
    (source / 'fmriprep' / 'report-link').symlink_to('asset.txt')
    result, = publish_pairs.publish(tmp_path, [case])
    assert result['delivery_status'] == 'processing_complete_QC_pending'
    assert not (target / 'fmriprep').is_symlink()
    assert (target / 'fmriprep' / 'report-link').readlink() == Path('asset.txt')
    assert (target / 'fmriprep' / 'report-link').read_text() == 'figure'
    result, = publish_pairs.publish(tmp_path, [case])
    assert result['delivery_status'] == 'previously_published'


def cli(script, study, *args, success=True, env=None):
    cwd = next(folder for folder in study.parents if folder.is_dir())
    result = subprocess.run([sys.executable, LAB / script, study, *args], cwd=cwd,
                            env=env, capture_output=True, text=True)
    assert (result.returncode == 0) is success, result.stdout + result.stderr
    return result


@pytest.mark.parametrize(('script', 'action'), [
    ('🔴01-selection/code/01_00_select_scans.py', None),
    ('🔴02-dicom-to-nifti/code/02_00_convert_dicom.py', 'nifti'),
    ('🔴03-bids/code/02_00_prepare_bids.py', 'convert'),
    ('🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', 'bind'),
    ('🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py', 'preprocess'),
    ('🔴05-postprocessing-XCP-D/code/04_00_postprocess.py', 'postprocess'),
    ('🔴08-export/code/05_00_export.py', 'export'),
    ('🔴07-quality-control/code/06_00_review_cohort.py', 'iqms'),
    ('🔴09-harmonization/code/07_00_harmonize.py', 'audit'),
])
@pytest.mark.parametrize('relative_bids', ['bids', '02-bids/rawdata'])
@pytest.mark.parametrize('use_study_folder', [True, False])
def test_managed_bids_positional_dispatch(tmp_path, monkeypatch, script, action, relative_bids, use_study_folder):
    from support.start import _study as study
    raw = tmp_path / relative_bids
    if action not in (None, 'nifti', 'convert'):
        raw.mkdir(parents=True)
        (raw / 'dataset_description.json').write_text('{"Name":"Synthetic BIDS","BIDSVersion":"1.10.0"}')
    received = []
    dispatch = study.run
    monkeypatch.setattr(study, 'run', lambda cli, entry, **kwargs: dispatch(cli, received.append, **kwargs))
    argv = [str(LAB / script), str(tmp_path if use_study_folder else raw)]
    if action in ('iqms', 'audit'):
        argv.append(action)
    monkeypatch.setattr(sys, 'argv', argv)
    runpy.run_path(argv[0], run_name='__main__')
    args, = received
    assert args.study == tmp_path.resolve()
    assert getattr(args, 'action', None) == action
    resolved_at_dispatch = action == 'preprocess' or (not use_study_folder and action in ('convert', 'bind'))
    assert getattr(args, 'bids', None) == (raw.resolve() if resolved_at_dispatch else None)
    assert not (raw / '03-imaging').exists()


def test_bids_location_errors_precede_dispatch(tmp_path, monkeypatch, capsys):
    from support.start import _study as study
    managed = tmp_path / 'study/02-bids/rawdata'
    managed.parent.mkdir(parents=True)
    external = tmp_path / 'separate dataset'
    external.mkdir()
    (external / 'dataset_description.json').write_text('{}')
    child = external / 'sub-example'
    child.mkdir()
    malformed = tmp_path / 'rawdata'
    malformed.mkdir()
    def reject(location, action='preprocess', flags=()):
        cli = study.parser('location test', ('preprocess', 'bind', 'convert'))
        cli.add_argument('--bids', type=Path)
        monkeypatch.setattr(sys, 'argv', ['test', str(location), action, *flags])
        with pytest.raises(SystemExit) as stopped:
            study.run(cli, lambda args: pytest.fail('Invalid location was dispatched'))
        assert stopped.value.code == 2
        return capsys.readouterr().err
    for bad in ('', '  ', external, child, malformed, managed):
        reject(bad)
    reject(managed, 'bind')
    reject(tmp_path / 'absent study/02-bids/rawdata', 'convert')
    managed.mkdir()
    reject(managed, 'convert')
    (managed / 'dataset_description.json').write_text('{}')
    assert 'different datasets' in reject(managed, flags=('--bids', str(external)))
    linked = tmp_path / 'linked study/02-bids/rawdata'
    linked.parent.mkdir(parents=True)
    linked.symlink_to(external, target_is_directory=True)
    assert 'new BIDS destination' in reject(linked, 'convert')
    assert 'different datasets' in reject(linked, flags=('--bids', str(managed)))
    linked.unlink()
    linked.symlink_to(tmp_path / 'missing', target_is_directory=True)
    reject(linked, 'bind')
    reject(linked, 'convert')
    elsewhere = tmp_path / 'redirected study'
    elsewhere.mkdir()
    (elsewhere / '02-bids').symlink_to(managed.parent, target_is_directory=True)
    reject(elsewhere / '02-bids/rawdata')
    legacy = tmp_path / '02-bids/archive/rawdata'
    (legacy / 'collections').mkdir(parents=True)
    args = SimpleNamespace(study=str(legacy), action='preprocess', bids=external)
    assert study.locate_study(args) == legacy and args.bids == external
    assert not list(tmp_path.rglob('03-imaging'))


def test_study_root_named_bids_prefers_its_canonical_dataset(tmp_path, monkeypatch):
    from support.start import _study as study
    work = tmp_path / 'bids'
    for relative in ('bids', '02-bids/rawdata'):
        dataset = work / relative
        dataset.mkdir(parents=True)
        (dataset / 'dataset_description.json').write_text('{}')
    args = SimpleNamespace(study=str(work), action='preprocess', bids=None)
    assert study.locate_study(args) == work and args.bids == work / 'bids'


def study_inputs(study, *, earlier=True):
    tables = study / ('LONI_download/clindata' if earlier else 'shared-clindata')
    tables.mkdir(parents=True)
    collections = study / ('collections' if earlier else '01-collections')
    collections.mkdir()
    scans, grades = [], []
    for iid, kind, label, desc in [('100', 'T1', 'T1w', 'MPRAGE'), ('200', 'EPI', 'BOLD', 'Resting State fMRI')]:
        uid = '1.2.' + iid
        scans.append(dict(spine(iid), SeriesInstanceUID=uid, SeriesType=label, SeriesDescription=desc))
        grades.append(quality(iid, SERIES_TYPE=label, SERIESINSTANCEUID=uid))
        write(collections / (kind + '.csv'), [collection(iid, Phase='ADNI3', Description=desc, Age='70')])
    write(tables / 'MRIQC.csv', scans)
    write(tables / 'MAYO_ADNI3.csv', grades)
    (tables / 'MAYO_GO2.csv').write_text('LONI_IMAGE,PTID\n')
    (tables / 'DELMRSCANS.csv').write_text('IMAGEID,SUBJECTID,SCANDATE,DELETEDATE\n')
    write(tables / 'NFQ.csv', [dict(LONIImage='I200', RID='9999', StudyDate='2020-01-01',
                                    SeriesInstanceUID='1.2.200', OVERALLQC='2', SLICETIMING='')])
    return tables


def test_step1_terminal_counts_reused_t1_and_verifies_retry(tmp_path, monkeypatch, capsys):
    pytest.importorskip('rich')
    study = tmp_path / 'Study [A]'
    tables = study_inputs(study)
    epi = study / 'collections/EPI.csv'
    write(epi, read(epi) + [collection('201', Phase='ADNI3', Description='Resting State fMRI', Age='70')])
    mriqc = tables / 'MRIQC.csv'
    write(mriqc, read(mriqc) + [dict(spine('201'), SeriesInstanceUID='1.2.201',
                                    SeriesDescription='Resting State fMRI')])
    grades = tables / 'MAYO_ADNI3.csv'
    write(grades, read(grades) + [quality('201', SERIESINSTANCEUID='1.2.201')])
    nfq = tables / 'NFQ.csv'
    write(nfq, read(nfq) + [dict(read(nfq)[0], LONIImage='I201', SeriesInstanceUID='1.2.201')])
    cli = import_module('🔴01-selection.code.01_00_select_scans')
    output = study / 'Custom selection'
    monkeypatch.setattr(sys, 'argv', [cli.__file__, str(study), '--step-dir', str(output)])
    monkeypatch.setattr(sys.stdout, 'isatty', lambda: True)
    monkeypatch.setenv('TERM', 'xterm-256color')
    cli.main()
    text = capsys.readouterr().out
    assert 'ADNI Pipeline | Step 01' in text and str(output) in text
    assert 'Selected pairs  2' in text and 'Download IDs    3' in text and 'EPI 2  ·  T1w 1' in text
    assert text.index('2/2 EPIs (100%)') < text.index('download list verified') < text.index('Success')
    (output / '2.selected-data/09.download-candidates.txt').write_text('')
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 1
    text = capsys.readouterr().out
    assert 'Failed' in text and 'Success' not in text and 'Saved to' not in text


def test_scan_deletions_are_optional_and_study_exclusions_are_separate(tmp_path):
    script = '🔴01-selection/code/01_00_select_scans.py'
    for variant in ('absent', 'automatic', 'deleted', 'exclusions'):
        study = tmp_path / variant
        tables = study_inputs(study)
        default = tables / 'DELMRSCANS.csv'
        default.unlink()
        options = []
        if variant == 'exclusions':
            path = tmp_path / 'reviewed.csv'
            write(path, [dict(IMAGE_ID='200', PTID='999_S_9999', MRI_STUDY_DATE='2020-01-01',
                              MODALITY='EPI', REASON='reviewed_failure', CONFIRMED='1')])
            options = ['--exclusions', path]
        elif variant != 'absent':
            path = default if variant == 'automatic' else tmp_path / 'removed.csv'
            write(path, [dict(IMAGEID='I200', SUBJECTID='999_S_9999',
                              SCANDATE='2020-01-01', DELETEDATE='2020-02-01')])
            if variant == 'deleted':
                options = ['--deleted', path]
        result = cli(script, study, *options)
        assert 'has no DELMRSCANS.csv' not in result.stdout
        ids = (study / 'Step01_selection/2.selected-data/09.download-candidates.txt').read_text().split()
        assert set(ids) == ({'I100', 'I200'} if variant == 'absent' else set())


@pytest.mark.parametrize('external_bids', [False, True])
@pytest.mark.parametrize('earlier', [False, True])
def test_study_select_convert_bind_clinical(tmp_path, imaging, external_bids, earlier):
    study = tmp_path / 'private study'
    tables = study_inputs(study, earlier=earlier)
    managed = study / 'bids'
    for location in (study, managed):
        cli('🔴01-selection/code/01_00_select_scans.py', location)
    assert set((study / 'Step01_selection/2.selected-data/09.download-candidates.txt').read_text().split()) == {'I100', 'I200'}
    _, _, _, _, bids = make_bids(tmp_path)
    # Simulate anonymized converter sidecars without series UIDs.
    for sidecar in bids.glob('sub-*/ses-*/*/*.json'):
        metadata = json.loads(sidecar.read_text())
        del metadata['SeriesInstanceUID']
        sidecar.write_text(json.dumps(metadata))
    from test_direct_conversion import source
    review = study / ('review' if earlier else 'shared-review')
    review.mkdir()
    raw = study / ('LONI_download/sourcedata' if earlier else '02-sourcedata')
    # Match the converter fixture's 4x4x4 anatomy and eight BOLD volumes.
    source(raw, '100', Rows=4, Columns=4)
    source(raw, '200', Rows=4, Columns=4, volumes=8)
    # Isolate the third-party executable; the source checks, receipts and binding are real.
    exe = tmp_path / 'dcm2niix'
    exe.write_text(f"""#!{sys.executable}
from pathlib import Path
import os, shutil, sys, pydicom
if sys.argv[1] == '--version':
    print('v1.0.20240202')
    sys.exit(3)
uid = pydicom.dcmread(next(Path(sys.argv[-1]).glob('*.dcm')), stop_before_pixels=True).SeriesInstanceUID
out = Path(sys.argv[sys.argv.index('-o') + 1])
src = Path(os.environ['STUDY_FIXTURE'])
for ext in ('.nii.gz', '.json'):
    suffix = '_T1w' if uid == '1.2.100' else '_bold'
    file, = src.glob('sub-*/ses-*/*/*' + suffix + ext)
    shutil.copy(file, out / (uid + ext))
""")
    exe.chmod(0o700)
    env = dict(os.environ, PATH=str(tmp_path) + os.pathsep + os.environ['PATH'], STUDY_FIXTURE=str(bids))
    rawdata = tmp_path / 'BIDS outside study' if external_bids else managed
    bids_args = ['--bids', rawdata] if external_bids else []
    nifti = study / 'nifti_from_dicom' if external_bids else tmp_path / 'converted scan files'
    selection_args = []
    if external_bids:
        external_receipts = tmp_path / 'separate receipts'
        external_receipts.mkdir()
        moved = (study / 'Step01_selection/2.selected-data/07.run-manifest.json').rename(external_receipts / 'other.json')
        selection_args = ['--selection', moved]
    cli('🔴02-dicom-to-nifti/code/02_00_convert_dicom.py', study, nifti, *selection_args, env=env)
    assert len(list(nifti.glob('999_S_9999/*/*.nii.gz'))) == 2
    originals = {path.stem.rsplit('_I', 1)[1]: path.read_bytes() for path in nifti.glob('999_S_9999/*/*.json')}
    assert set(originals) == {'100', '200'}
    assert all('SeriesInstanceUID' not in json.loads(data) for data in originals.values())
    assert not (nifti / 'sourcedata/conversion/pair-records.json').exists()
    cli('🔴03-bids/code/02_00_prepare_bids.py', study, nifti, *bids_args)
    assert len(list(nifti.glob('999_S_9999/*/*'))) == 4
    if external_bids:
        managed.symlink_to(rawdata, target_is_directory=True)
    from support.pipeline._participant_metadata import participant_rows
    recorded = list(participant_rows(rawdata / 'sub-999S9999/sub-999S9999_mapping.json'))
    assert not (rawdata / 'sourcedata').exists()
    audit = {r['IMAGE_ID']: r for r in read(nifti / 'conversion-audit.tsv')}
    for record in recorded:
        iid = record['SOURCE_IMAGE_ID']
        source_json = nifti / (record['ORIGINAL_NIFTI'].removesuffix('.nii.gz') + '.json')
        sidecar = (rawdata / record['BIDS_NIFTI']).with_suffix('').with_suffix('.json')
        assert source_json.read_bytes() == originals[iid]
        assert sha(source_json) == record['ORIGINAL_JSON_SHA256']
        assert sha(sidecar) == record['CONVERTED_JSON_SHA256']
        assert json.loads(sidecar.read_text())['SeriesInstanceUID'] == '1.2.' + iid
        assert record['DICOM_MANIFEST_SHA256'] == audit[iid]['DICOM_MANIFEST_SHA256']
    assert {r['SOURCE_IMAGE_ID']: r['NIFTI_SHA256'] for r in recorded} == {
        r['SOURCE_IMAGE_ID'].lstrip('I'): r['NIFTI_SHA256'] for r in read(tmp_path / 'hashes.csv')}
    assert 'Verified pairs: 1' in cli('🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', study, *bids_args).stdout
    assert 'Verified pairs: 1' in cli('🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', managed).stdout
    receipt = study / 'Step04A_preparation/binding/07.binding-receipt.json'
    plans = imaging.cohort_plans(receipt, None, rawdata)
    assert plans == imaging.cohort_plans(receipt, None)
    plan, = plans
    assert plan['session'] == 'EPII200T1I100'
    for role, iid in [('epi', '200'), ('t1', '100')]:
        effective = Path(plan[role]['BIDS_JSON_PATH'])
        assert effective.is_relative_to(rawdata)
        assert json.loads(effective.read_text())['SeriesInstanceUID'] == '1.2.' + iid
    assert imaging.gate.execution_session(plan) == plan['session']
    template = imaging.template('local_batch.seeded.example.json')['preprocessing_template']
    template['freesurfer_license'] = str(study / 'license.txt')
    prep = tmp_path / 'preprocessing.yaml'
    prep.write_text(yaml.safe_dump(template))
    config = imaging.gate.prepare(receipt, plan['epi_key'], study / 'isolated-pair', prep)
    assert imaging.gate.dispatch(config, 'check')['verified_pair'] == plan['epi_key']
    isolated = yaml.safe_load(config.read_text())
    assert isolated['runs'][0]['session'] == plan['session']
    assert all('ses-' + plan['session'] in p.parts
               for p in imaging.gate.backend().paths_for(isolated, isolated['runs'][0]).values())
    (study / '03-imaging').mkdir(exist_ok=True)
    (study / '03-imaging/cohort.json').write_text(json.dumps(
        dict(receipt=str(receipt), sha256=sha(receipt), epi_keys=[plan['epi_key'] for plan in plans])))
    from support.pipeline._session_mapping import mapped_scan, session_index
    index = session_index(study, [plan['session']])
    label = ('sub-' + plan['subject'], 'ses-' + plan['session'])
    assert mapped_scan(index, *label, '200', plan['date'], t1_id='100', t1_date=plan['t1_date']) == read(
        study / 'Step01_selection/2.selected-data/bids_session_mapping.tsv')[0]
    qc_folder = study / '03-imaging'
    qc_folder.mkdir(exist_ok=True)
    pair = qc_folder / 'results' / plan['ptid'] / plan['session']
    meta = dict(subject=plan['subject'], execution_session_label=plan['session'], epi_image_id='200',
                epi_date=plan['date'], mt1_image_id='100', mt1_date=plan['t1_date'])
    (qc_folder / 'processed-pairs.json').write_text(json.dumps(dict(config_id='review', pairs=[str(pair)])))
    qc = SimpleNamespace(config_id='review', pairs=lambda: [pair], verify_complete_pair=lambda path: meta)
    assert common.qc_pairs(qc_folder, qc) == {pair: label}
    meta['mt1_date'] = '2019-12-31'
    with pytest.raises(ValueError, match='T1 identity or acquisition date'):
        common.qc_pairs(qc_folder, qc)
    with pytest.raises(ValueError, match='does not match the verified pairs'):
        imaging.cohort_plans(receipt, None, study)
    assert cli('🔴03-bids/code/02_00_prepare_bids.py', study, *bids_args, env=env, success=False).returncode == 1
    final = study / '03-imaging/postprocessing/test/finalizations/one'
    final.mkdir(parents=True)
    included, _, dx, pt = clinical_fixture(tmp_path)
    write(included, [dict(read(included)[0], sub='sub-' + plan['subject'], ses='ses-' + plan['session'])])
    shutil.copy(included, final / 'final_included_runs.tsv')
    shutil.copy(included, final / 'final_qc_master.tsv')
    (final / 'summary.json').write_text(json.dumps(dict(cohort_finalization_deferred=False)))
    write(final / 'clinical_scan_links.tsv', [dict(read(included)[0], Image_ID='200', Scan_Date='2020-01-01')])
    (study / '03-imaging/finalization.json').write_text(json.dumps(dict(final_qc=str(final / 'final_qc_master.tsv'),
                                                                sha256=sha(final / 'final_qc_master.tsv'))))
    shutil.copy(dx, tables / 'DXSUM.csv')
    shutil.copy(pt, tables / 'PTDEMOG.csv')
    (review / 'confirmed-st-absence.csv').write_text('IMAGE_ID,PTID,MRI_STUDY_DATE,ST_STATUS,EVIDENCE_REF\n')
    for location in (study, managed):
        cli('🔴07-quality-control/code/06_00_review_cohort.py', location, 'clinical')
    row, = read(study / '03-imaging/inclusion/inclusion_audit.tsv')
    assert row['MRI_AGE_YEARS'] == '70.0' and row['SERIES_UID'] == '1.2.200' and row['CLINICAL_STATUS'] == 'pass'
    sidecar, = rawdata.glob('sub-*/ses-*/func/*bold.json')
    saved = sidecar.read_bytes()
    sidecar.write_text('{}')
    assert 'changed' in cli('🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', study, *bids_args, success=False).stderr
    sidecar.write_bytes(saved)
    if external_bids:
        managed.unlink()
        managed.symlink_to(bids, target_is_directory=True)
        (bids / 'dataset_description.json').write_text('{}')
        result = cli('🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py', study, '--dry-run', success=False)
        assert 'does not match the verified pairs' in result.stderr
        result = cli('🔴07-quality-control/code/06_00_review_cohort.py', managed, 'clinical', success=False)
        assert 'does not match the verified pairs' in result.stderr


def make_existing_original(tmp_path, original, identity='complete'):
    _, _, _, _, source = make_bids(tmp_path)
    for iid, modality, kind in [('100', 'T1', 'anat'), ('200', 'EPI', 'func')]:
        nii, = source.glob(f'sub-*/ses-*/{kind}/*.nii.gz')
        stem = original / '999_S_9999' / modality / f'999_S_9999_{modality}_2020-01-01_I{iid}'
        stem.parent.mkdir(parents=True)
        shutil.copyfile(nii, stem.with_suffix('.nii.gz'))
        meta = json.loads(nii.with_suffix('').with_suffix('.json').read_text())
        if modality == 'EPI' and identity == 'missing_uid':
            del meta['SeriesInstanceUID']
        if modality == 'EPI' and identity == 'wrong_uid':
            meta['SeriesInstanceUID'] = '1.2.999'
        stem.with_suffix('.json').write_text(json.dumps(meta))
    return {p: sha(p) for p in original.rglob('*') if p.is_file()}


def mayo_phase_row(iid, direction):
    return dict(loni_image='I' + iid, RID='9999', series_date='20200101', series_type='fMRI', loni_study='S99',
                loni_series='S' + iid, series_number=iid, series_quality='2', series_selected='1',
                study_overallpass='1', series_comments='', study_comments='', fMRI_phase_direction=direction)


def test_step4b_metadata_record_values():
    from support.pipeline._preprocessing_inputs import recorded_value

    assert recorded_value([0, 0.5]) == [0, 0.5]
    assert recorded_value('j-') == 'j-'
    for value in (float('nan'), float('inf'), -float('inf')):
        assert recorded_value([0, value]) is None


@pytest.mark.parametrize('timing', ['on', 'off'])
@pytest.mark.parametrize('epi', ['on', 'off'])
def test_preprocess_step3_only(tmp_path, imaging, monkeypatch, capsys, timing, epi, protocol_checkout):
    import nibabel as nib
    import numpy as np

    from openpyxl import load_workbook

    option = [] if epi == 'on' else ['--epi-correction', 'off']
    if timing == 'off':
        option.extend(['--slice-timing-correction', 'off'])
    expected = ['syn' if epi == 'on' else 'none', 'none']
    if timing == 'off':
        expected.append('none')
    study = tmp_path / 'study with spaces'
    original = tmp_path / 'original'
    make_existing_original(tmp_path, original)
    bold, = original.glob('*/EPI/*.json')
    meta = json.loads(bold.read_text())
    meta.update(RepetitionTime=3., PercentPhaseFOV=100, SliceTiming=[i * .05 for i in range(56)])
    for iid, missing in [('200', None), ('201', 'PhaseEncodingDirection'), ('202', 'SliceTiming')]:
        path = bold.with_name(bold.name.replace('I200', 'I' + iid))
        fields = dict(meta, SeriesInstanceUID='1.2.' + iid)
        if missing:
            del fields[missing]
        if iid == '202':
            del fields['PhaseEncodingDirection']
        path.write_text(json.dumps(fields))
        image = nib.Nifti1Image(np.zeros((4, 4, 56, 160), dtype=np.float32), np.eye(4))
        image.header.set_xyzt_units('mm', 'sec')
        if iid != '202':
            image.header.set_dim_info(slice=2)
        image.header.set_zooms((1, 1, 3, 3))
        nib.save(image, path.with_suffix('.nii.gz'))
    study.mkdir()
    dataset = study / STEP3_DIR
    cli('🔴03-bids/code/02_00_prepare_bids.py', study, original, '--bids', dataset)
    original.rename(tmp_path / 'offline')
    assert not (dataset / 'dataset_description.json').exists()
    baseline = {p: sha(p) for p in dataset.rglob('*') if p.is_file()}
    (study / 'license.txt').touch()
    entry = LAB / '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py'
    folder = study / 'Step04B_preprocessing-fMRIPrep'
    batch = imaging.template('local_batch.seeded.example.json')
    digests = dict(zip(batch['preprocessing_template']['images'].values(), batch['pinned_images'].values()))
    monkeypatch.setattr(imaging, 'ensure_docker_ready', lambda: None)
    monkeypatch.setattr(imaging, 'allocate_stage', lambda *a, **kw: dict(
        memory_gib_per_job=8, cpus_per_job=2, concurrent_jobs=1))
    backend = imaging.gate.backend()
    monkeypatch.setattr(backend, 'image_record', lambda tag: dict(resolved=digests[tag]))
    monkeypatch.setattr(imaging.gate, 'backend', lambda: backend)
    # Exercise real source inspection in a private repository with an edited guide.
    _, checkout_root = protocol_checkout
    monkeypatch.setitem(backend.intake.__globals__, 'REPO', checkout_root / 'support/pipeline')
    guide = checkout_root / 'support/pipeline/00_11_troubleshooting.md'
    guide.write_text('# Local notes')
    commands = []

    def schedule(stage, root, plans, allocation, worker, *, prepare_first, **kwargs):
        prepare_first(allocation)
        for plan in plans:
            case = common.case_path(root, plan)
            config = imaging.gate.prepare(root / 'step3-inputs.json', plan['epi_key'], case / 'pair',
                                          root / 'preprocessing.yaml')
            cfg = yaml.safe_load(config.read_text())
            run, = cfg['runs']
            assert run['phase'] == 'unknown'
            assert sha(backend.paths_for(cfg, run)['bold_json']) == baseline[Path(plan['epi']['BIDS_JSON_PATH'])]
            backend.intake(cfg)
            provenance = Path(cfg['runtime']) / 'results/step5/intake_provenance.json'
            source = json.loads(provenance.read_text())['protocol_source']
            assert source['protocol_clean'] and source['protocol_source_version'] == 2
            assert source['uncommitted_documentation_files'] == ['RS-fMRI+T1/support/pipeline/00_11_troubleshooting.md']
            eligible, decisions = common.intake_status(case, plan, run['session'])
            assert eligible and read(decisions)[0]['strict_upstream_eligible'] == 'False'
            commands.append(backend.command(cfg, 'fmriprep', run, batch['pinned_images']['fmriprep'])[0])

    monkeypatch.setattr(imaging, 'run_jobs', schedule)
    monkeypatch.setattr(imaging, 'verified_handoff', lambda folder: {'pairs': []})
    monkeypatch.setattr(sys, 'argv', [str(entry), str(study), *option])
    runpy.run_path(str(entry), run_name='__main__')
    assert ('Missing SliceTiming' in capsys.readouterr().err) == (timing == 'on')
    report = study / (folder.name + '_❌fail') / 'failed_scans.xlsx'
    if timing == epi == 'off':
        assert not report.parent.exists()
    else:
        book = load_workbook(report)
        assert book.sheetnames == ['Preprocessing Skipped', 'EPI Correction Skipped']
        full, partial = book.worksheets
        assert [row[1] for row in list(full.values)[1:]] == (['I202'] if timing == 'on' else [])
        missed = ['I201'] + (['I202'] if timing == 'off' else [])
        assert [row[1] for row in list(partial.values)[1:]] == (missed if epi == 'on' else [])
        for sheet, reason in zip(book.worksheets, ('Missing SliceTiming', 'Missing PhaseEncodingDirection')):
            assert sheet.freeze_panes == 'A2' and sheet.auto_filter.ref == sheet.dimensions
            for row in list(sheet.values)[1:]:
                assert (row[0], row[3], row[5], row[6]) == ('999_S_9999', 'I100', study.name, reason)
        book.close()
    from support.start._step_paths import processing_path
    public = folder / '999_S_9999'
    assert list(folder.iterdir()) == [public]
    folder = processing_path(study, 'Step04B')
    record = json.loads((folder / 'step3-inputs.json').read_text())
    assert record['slice_timing_correction'] == timing
    assert [p['epi_image_id'] for p in record['plans']] == ['200', '201', '202'][:len(expected)]
    assert [p['sdc'] for p in record['plans']] == expected
    assert [p['epi_image_id'] for p in record['skipped']] == (['202'] if timing == 'on' else [])
    images = public / 'images'
    assert {p.name: sha(p) for p in images.glob('*.json')} == record['image_records']
    first, second, third = [json.loads((images / f'I{iid}.json').read_text()) for iid in (200, 201, 202)]
    assert [first['sdc'], second['sdc']] == expected[:2]
    assert first['batch_id'] == study.name and first['t1_image_id'] == '100'
    assert first['slice_timing'] == meta['SliceTiming'] and first['phase_encoding_direction'] == 'j'
    assert second['reason'] == ('EPI correction disabled' if epi == 'off' else 'Missing PhaseEncodingDirection')
    assert third['slice_timing_correction'] == timing and third['slice_timing'] is None
    validate_sidecars = import_module('🔴06-archive-merge.code.internal._06_04_subjects').validate_sidecars
    mapping, = dataset.glob('sub-*/*_mapping.json')
    metadata = {'bids/' + str(p.relative_to(dataset)): json.loads(p.read_text())
                for p in dataset.glob('sub-*/ses-*/*/*.json')}
    metadata.update({'03-imaging/images/' + p.name: json.loads(p.read_text()) for p in images.glob('*.json')})
    validate_sidecars(json.loads(mapping.read_text()), metadata)
    if timing == 'on':
        assert third['decision'] == 'skipped' and third['reason'] == 'Missing SliceTiming'
        assert third['sdc'] is None and not (folder / 'cases/I202').exists()
    else:
        assert third['decision'] == 'preprocess' and third['sdc'] == 'none'
    assert not (study / 'Step04A_preparation').exists()
    assert all(sha(p) == digest for p, digest in baseline.items())
    assert len(commands) == len(expected)
    for cmd, method in zip(commands, expected):
        assert ('slicetiming' in cmd) == (timing == 'off')
        assert cmd[cmd.index('--ignore') + 1] == 'fieldmaps'
        assert ('--use-syn-sdc' in cmd) == ('syn-sdc' in cmd) == (method == 'syn')
    assert len(common.cohort_inputs(folder)[1]) == len(expected)
    assert common.phase_checks(folder, {folder: ('sub-999S9999', 'ses-EPII201T1I100')})[
        'sub-999S9999', 'ses-EPII201T1I100'][2]['phase_qc_status'] == 'not_comparable'
    # Retry without options. The same report covers the full original selection, including excluded images.
    before = sha(report) if report.exists() else None
    monkeypatch.setattr(imaging, 'run_jobs', lambda *args, **kwargs: None)
    monkeypatch.setattr(sys, 'argv', [str(entry), str(study)])
    runpy.run_path(str(entry), run_name='__main__')
    assert (sha(report) if report.exists() else None) == before
    config_path = folder / 'cases/I201/pair/verified-config.yaml'
    config = yaml.safe_load(config_path.read_text())
    opposite_timing = 'off' if timing == 'on' else 'on'
    monkeypatch.setattr(sys, 'argv', [str(entry), str(study), '--slice-timing-correction', opposite_timing, '--dry-run'])
    with pytest.raises(SystemExit):
        runpy.run_path(str(entry), run_name='__main__')
    assert 'Slice timing correction differs' in capsys.readouterr().err
    config_path.write_text(yaml.safe_dump(dict(config, slice_timing_correction=opposite_timing)))
    with pytest.raises(ValueError, match='Runtime slice timing correction differs'):
        imaging.gate.dispatch(config_path, 'check')
    config['runs'][0]['sdc'] = 'syn'
    config_path.write_text(yaml.safe_dump(config))
    with pytest.raises(ValueError, match='Runtime EPI correction differs'):
        imaging.gate.dispatch(config_path, 'check')
    opposite = 'on' if epi == 'off' else 'off'
    monkeypatch.setattr(sys, 'argv', [str(entry), str(study), '--epi-correction', opposite, '--dry-run'])
    with pytest.raises(SystemExit):
        runpy.run_path(str(entry), run_name='__main__')
    assert 'EPI correction differs' in capsys.readouterr().err
    image = images / 'I201.json'
    content = image.read_bytes()
    image.write_text('{}')
    with pytest.raises(ValueError, match='image record changed'):
        common.cohort_inputs(folder)
    image.write_bytes(content)
    sidecar = Path(record['plans'][0]['epi']['BIDS_JSON_PATH'])
    sidecar.write_text('{}')
    with pytest.raises(ValueError, match='changed after binding'):
        common.cohort_inputs(folder)


def test_all_missing_slice_timing_skips_before_docker(tmp_path):
    study = tmp_path / 'study'
    original = study / STEP2_DIR
    make_existing_original(tmp_path, original)
    bold, = original.glob('*/EPI/*.json')
    meta = json.loads(bold.read_text())
    del meta['SliceTiming']
    bold.write_text(json.dumps(meta))
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    command = '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py'
    folder = study / 'Step04B_preprocessing-fMRIPrep'
    report = study / (folder.name + '_❌fail') / 'failed_scans.xlsx'
    preview = cli(command, study / STEP3_DIR, '--dry-run')
    assert 'Missing SliceTiming' in preview.stderr and not folder.exists() and not report.parent.exists()
    result = cli(command, study)
    assert '0 ready' in result.stdout and '1 skipped' in result.stdout
    assert not (folder / 'cohort.json').exists() and not (folder / 'cases').exists()
    subject = folder / '999_S_9999'
    assert list(folder.iterdir()) == [subject]
    assert json.loads((subject / '999_S_9999_preprocessing.json').read_text())['sessions'][0]['reason'] == 'Missing SliceTiming'
    assert json.loads((subject / 'images/I200.json').read_text())['decision'] == 'skipped'
    digest = sha(report)
    import shutil
    shutil.rmtree(folder)
    stale = study / 'shared-metadata/imaging/Step04B'
    stale.mkdir(parents=True)
    (stale / 'cohort.json').write_text('{"receipt":"missing"}')
    (stale.parent.parent / 'step-folders.json').write_text(json.dumps({'Step04B': folder.name}))
    cli(command, study)
    assert (subject / 'images/I200.json').is_file()
    assert (subject / '.execution/Step04B/step3-inputs.json').is_file()
    assert (stale / 'cohort.json').read_text() == '{"receipt":"missing"}'
    assert sha(report) == digest
    report.unlink()
    cli(command, study)
    assert report.exists()


@pytest.mark.parametrize('times', [[], [0.5]])
def test_step4b_report_uses_custom_folder_only_for_missing_timing(tmp_path, times):
    study = tmp_path / 'study'
    original = study / STEP2_DIR
    make_existing_original(tmp_path, original)
    bold, = original.glob('*/EPI/*.json')
    meta = json.loads(bold.read_text())
    meta['SliceTiming'] = times
    del meta['PhaseEncodingDirection']
    bold.write_text(json.dumps(meta))
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    command = '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py'
    cli(command, study, '--step-dir', study / 'custom')
    report = study / 'custom_❌fail' / 'failed_scans.xlsx'
    if times:
        assert not report.exists()
        assert list((report.parent / '999_S_9999').glob('*.json'))
        assert 'SliceTiming count/type mismatch' in (study / 'custom/999_S_9999/images/I200.json').read_text()
    else:
        assert report.is_file()
        assert not (study / 'Step04B_preprocessing-fMRIPrep_❌fail').exists()


@pytest.mark.parametrize('invalid', [False, True])
def test_only_epi_lacks_direction_no_preprocessing_plan(tmp_path, invalid):
    from openpyxl import load_workbook
    study = tmp_path / 'study'
    tables = study_inputs(study)
    (tables / 'MAYO_GO2.csv').unlink()
    original = study / 'nifti_from_dicom'
    make_existing_original(tmp_path, original)
    first, = original.glob('*/EPI/*.json')
    meta = json.loads(first.read_text())
    if invalid:
        meta['PhaseEncodingDirection'] = 'AP'
    else:
        del meta['PhaseEncodingDirection']
    first.write_text(json.dumps(meta))
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    failed = cli('🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', study, success=False)
    assert 'No pairs are ready for imaging' in failed.stderr
    assert json.loads((study / 'Step04A_preparation/binding/05.execution-plans.json').read_text()) == []
    sheet = load_workbook(study / 'Step04A_preparation_❌fail/pipeline_errors.xlsx')['Errors']
    headers, *rows = sheet.values
    skipped, = [r for r in (dict(zip(headers, row)) for row in rows) if r['Status'] == 'Skipped']
    assert skipped['Participant'] == '999_S_9999' and skipped['EPI Image ID'] == '200'
    assert skipped['T1 Image ID'] == '100' and 'PhaseEncodingDirection' in skipped['Reason']
    assert ('Invalid PhaseEncodingDirection' if invalid else 'Missing PhaseEncodingDirection') in skipped['Reason']


@pytest.mark.parametrize('unresolved', ['', 'Indeterminate', None])
def test_bind_reports_unsigned_epi_and_restores_matched_mayo_direction(tmp_path, imaging, unresolved):
    recover = unresolved is not None
    study = tmp_path / 'study'
    tables = study_inputs(study)
    files = {
        study / 'collections/EPI.csv': collection('201', Phase='ADNI3', Description='Resting State fMRI', Age='70'),
        tables / 'MRIQC.csv': dict(spine('201'), SeriesInstanceUID='1.2.201',
                                  SeriesType='BOLD', SeriesDescription='Resting State fMRI'),
        tables / 'MAYO_ADNI3.csv': quality('201', SERIES_TYPE='BOLD', SERIESINSTANCEUID='1.2.201'),
        tables / 'NFQ.csv': dict(LONIImage='I201', RID='9999', StudyDate='2020-01-01',
                                 SeriesInstanceUID='1.2.201', OVERALLQC='2', SLICETIMING=''),
    }
    for path, row in files.items():
        write(path, [*read(path), row])
    write(tables / 'MAYO_GO2.csv', [mayo_phase_row('200', 'PA' if recover else 'AP'),
                                    mayo_phase_row('201', unresolved if recover else 'Indeterminate')])
    original = study / 'nifti_from_dicom'
    make_existing_original(tmp_path, original)
    first, = original.glob('*/EPI/*.json')
    second = first.with_name(first.name.replace('I200', 'I201'))
    meta = json.loads(first.read_text())
    meta.pop('PhaseEncodingDirection')
    if recover:
        first.write_text(json.dumps(meta))
    second.write_text(json.dumps(dict(meta, SeriesInstanceUID='1.2.201', ImageID='201')))
    shutil.copyfile(first.with_suffix('.nii.gz'), second.with_suffix('.nii.gz'))

    cli('🔴01-selection/code/01_00_select_scans.py', study)
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    bold, = (study / 'bids').glob('sub-*/ses-EPII200T1I100/func/*.json')
    missing, = (study / 'bids').glob('sub-*/ses-EPII201T1I100/func/*.json')
    assert ('PhaseEncodingDirection' in json.loads(bold.read_text())) == (not recover)
    assert 'PhaseEncodingDirection' not in json.loads(missing.read_text())
    assert not (study / 'bids/sourcedata').exists()
    before = {p: sha(p) for p in (study / 'bids').rglob('*') if p.is_file()}
    assert not (study / 'Step04A_preparation/binding').exists()
    prepare = '🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py'
    selection = study / 'Step01_selection/2.selected-data/07.run-manifest.json'
    selection.write_text('{}')
    (tables / 'MAYO_GO2.csv').unlink()
    first.write_text('{}')
    mismatch = cli(prepare, study, '--selection', selection, success=False)
    assert 'verification and selection disagree' in mismatch.stderr
    assert not (study / 'Step04A_preparation/binding').exists()
    if not recover:
        wrong = cli(prepare, study, '--mayo-qc', tables / 'MRIQC.csv', success=False)
        assert 'Mayo GO/2 QC table recorded by Step 1' in wrong.stderr
        assert not (study / 'Step04A_preparation/binding').exists()
    for _ in range(2):
        bound = cli(prepare, study)
        assert 'Verified pairs: 1' in bound.stdout
        assert 'EPI I201: missing or invalid PhaseEncodingDirection' in bound.stderr
    assert {p: sha(p) for p in (study / 'bids').rglob('*') if p.is_file()} == before
    metadata = study / 'Step04A_preparation/binding/metadata'
    phase = json.loads((metadata / 'preparation.json').read_text())['phase_encoding']
    assert '201' in phase['unresolved']
    if recover:
        assert phase['repairs']['200']['mayo_direction'] == 'PA'
        assert 'PhaseEncodingDirection' not in json.loads(bold.read_text())
    else:
        assert phase['repairs'] == {}
    assert not list(metadata.rglob('*.nii*'))
    plans = json.loads((study / 'Step04A_preparation/binding/05.execution-plans.json').read_text())
    assert [plan['epi_image_id'] for plan in plans] == ['200']
    effective = Path(plans[0]['epi']['BIDS_JSON_PATH'])
    assert effective == (metadata / bold.relative_to(study / 'bids') if recover else bold)
    assert Path(plans[0]['epi']['BIDS_NIFTI_PATH']) == bold.with_suffix('.nii.gz')
    assert Path(plans[0]['t1']['BIDS_JSON_PATH']).is_relative_to(study / 'bids')
    expected = dict(meta, ADNISubjectID='999_S_9999', ImageID='200', StudyDate='2020-01-01', TaskName='rest',
                    MatchedT1ImageID='100')
    published = json.loads(bold.read_text())
    assert published == (expected if recover else {**expected, 'PhaseEncodingDirection': 'j'})
    assert json.loads(effective.read_text()) == {**expected, 'PhaseEncodingDirection': 'j'}
    assert imaging.inputs.verify_plan(study / 'Step04A_preparation/binding/07.binding-receipt.json', plans[0]['epi_key']) == plans[0]
    from openpyxl import load_workbook
    sheet = load_workbook(study / 'Step04A_preparation_❌fail/pipeline_errors.xlsx')['Errors']
    headers, *rows = sheet.values
    errors = [dict(zip(headers, row)) for row in rows]
    assert 'verification and selection disagree' in errors.pop(0)['Reason']
    if not recover:
        assert errors.pop(0)['Command'] == 'bind'
    assert len(errors) == 2 and len({r['Run ID'] for r in errors}) == 2
    assert all(r['Status'] == 'Skipped' and r['EPI Image ID'] == '201'
               and 'PhaseEncodingDirection' in r['Reason'] for r in errors)
    reason = 'missing or indeterminate'
    assert all(reason in r['Reason'] for r in errors)
    folder = study / '03-imaging'
    folder.mkdir()
    receipt = study / 'Step04A_preparation/binding/07.binding-receipt.json'
    args = SimpleNamespace(study=study, bids=study / 'bids', binding=None, pairs=None)
    chosen, ready, record, _ = imaging.preprocessing_inputs(args, folder, {}, 'on', 'on')
    assert chosen == receipt and ready == plans and record is None
    imaging.settings(folder / 'cohort.json', dict(receipt=receipt, sha256=sha(receipt), epi_keys=[plans[0]['epi_key']]))
    key = 'sub-999S9999', 'ses-EPII200T1I100'
    epi, t1, comparison = common.phase_checks(folder, {folder: key})[key]
    assert (epi, t1) == ('200', '100')
    assert comparison['phase_qc_status'] == ('restored' if recover else 'mismatch')
    assert comparison['phase_json_direction'] == ('' if recover else 'j')
    assert comparison['phase_expected_direction'] == ('j' if recover else 'j-')
    if not recover:
        bold.write_text('{}')
        with pytest.raises(ValueError, match='changed'):
            common.phase_checks(folder, {folder: key})
    if unresolved == '':
        for path in (bold, effective, metadata / 'preparation.json',
                     study / 'bids/sub-999S9999/sub-999S9999_mapping.json'):
            saved = path.read_bytes()
            path.write_bytes(saved + b'\n')
            with pytest.raises(ValueError, match='changed'):
                imaging.preprocessing_inputs(args, folder, {}, 'on', 'on')
            assert 'changed' in cli('🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', study, success=False).stderr.lower()
            path.write_bytes(saved)
        assert 'Verified pairs: 1' in cli('🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', study).stdout


def test_new_bids_destination_keeps_previous_binding(tmp_path):
    study = tmp_path / 'study'
    study_inputs(study)
    original = study / 'nifti_from_dicom'
    make_existing_original(tmp_path, original)
    for number in (2, 3):
        shutil.copytree(original, tmp_path / f'input {number}')
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    command = '🔴03-bids/code/02_00_prepare_bids.py'
    folder = study / 'Step04A_preparation'
    saved = {}
    for number in range(1, 4):
        dataset = study / 'bids' if number == 1 else tmp_path / f'reviewed BIDS {number}'
        inputs = [] if number == 1 else [tmp_path / f'input {number}']
        cli(command, study, *inputs, '--bids', dataset)
        source_root = original if not inputs else inputs[0]
        assert not (dataset / 'sourcedata').exists()
        mapping = dataset / 'sub-999S9999/sub-999S9999_mapping.json'
        session, = json.loads(mapping.read_text())['Sessions']
        for role in ('FMRI', 'T1'):
            scan = session[role]
            stem = dataset / scan['BIDSStem']
            assert sha(stem.with_suffix('.json')) == scan['BIDSJSONSHA256']
            assert sha(stem.with_suffix('.nii.gz')) == scan['NiftiSHA256']
            source_json = source_root / (scan['OriginalStem'] + '.json')
            assert sha(source_json) == scan['OriginalJSONSHA256']
        assert not list((study / 'metadata').glob('bids_path_mapping*.json'))
        saved[mapping] = sha(mapping)
        output = folder / ('binding' if number == 1 else f'binding-{number}')
        for _ in range(2):
            assert str(output) in cli('🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', study,
                                      '--bids', dataset).stdout
        receipt = output / '07.binding-receipt.json'
        evidence = json.loads(receipt.read_text())['inputs']
        for role in ('FMRI', 'T1'):
            scan = session[role]
            assert sha(dataset / (scan['BIDSStem'] + '.json')) == scan['BIDSJSONSHA256']
        assert Path(evidence['pairing_receipt']['path']) == output / 'records/pairs.json'
        assert all(Path(item['path']).is_relative_to(dataset) or Path(item['path']).is_relative_to(output)
                   for item in evidence.values())
        assert not (folder / 'current.json').exists()
        assert any(item['path'] == str(mapping) for item in evidence.values())
        saved[receipt] = sha(receipt)
        assert all(sha(path) == digest for path, digest in saved.items())


def test_preparation_preserves_previous_binding_and_follows_the_new_receipt(tmp_path):
    study = tmp_path / 'study'
    tables = study_inputs(study)
    make_existing_original(tmp_path, study / 'nifti_from_dicom')
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    from support.start._step_paths import register_step
    previous = register_step(study, 'Step04A') / 'binding'
    previous.mkdir()
    (previous / 'settings.json').write_text(json.dumps({'bids_roots': [str(study / 'bids')]}))
    old = previous / '07.binding-receipt.json'
    old.write_text('{}')
    prepare = '🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py'
    assert 'Step 1 QC input' in cli(prepare, study, '--philips-nfq', tables / 'MRIQC.csv', success=False).stderr
    assert not (study / 'Step04A_preparation/binding-2').exists()
    cli(prepare, study, '--mayo-qc', tables / 'MAYO_GO2.csv', '--philips-nfq', tables / 'NFQ.csv')
    current = study / 'Step04A_preparation/binding-2/07.binding-receipt.json'
    before = sha(current)
    cli(prepare, study)
    assert old.read_text() == '{}' and sha(current) == before
    assert not (study / '02-bids/current.json').exists()


def test_revised_bids_and_binding_follow_the_study(tmp_path, imaging, monkeypatch, capsys):
    study = tmp_path / 'study'
    study_inputs(study)
    make_existing_original(tmp_path, study / 'nifti_from_dicom')
    revised_input = tmp_path / 'revised input'
    shutil.copytree(study / 'nifti_from_dicom', revised_input)
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    convert = '🔴03-bids/code/02_00_prepare_bids.py'
    prepare = '🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py'
    cli(convert, study)
    cli(prepare, study)
    default = study / 'Step04A_preparation/binding/07.binding-receipt.json'
    original = sha(default)
    dataset = tmp_path / 'external BIDS'
    revised = tmp_path / 'revised binding'
    cli(convert, study, revised_input, '--bids', dataset)
    entry = LAB / '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py'

    def preview(*flags, success=True):
        monkeypatch.setattr(sys, 'argv', [str(entry), str(study), '--dry-run', *map(str, flags)])
        if success:
            runpy.run_path(str(entry), run_name='__main__')
        else:
            with pytest.raises(SystemExit):
                runpy.run_path(str(entry), run_name='__main__')
        return capsys.readouterr().err

    cli(prepare, study, '--bids', dataset, '--binding-dir', revised)
    receipt = revised / '07.binding-receipt.json'
    assert str(revised) in cli(prepare, study, '--bids', dataset, '--binding-dir', revised).stdout
    assert sha(default) == original
    assert imaging.cohort_plans(receipt, None, dataset)
    # A detached validator or changed source must fail before the first Docker call or cohort lock.
    invalid = revised / 'unusable.json'
    bad = json.loads(receipt.read_text())
    bad['code']['path'] = str(tmp_path / 'unavailable-validator.py')
    invalid.write_text(json.dumps(bad))
    assert 'Step 4A' in preview('--binding', invalid, success=False)
    assert not (study / '03-imaging/cohort.json').exists()
    (study / 'license.txt').touch()
    seen = []
    def allocate(stage, folder, count, **kwargs):
        seen.append(count)
        return {'jobs': count}
    monkeypatch.setattr(imaging, 'allocate_stage', allocate)
    preview()
    preview('--binding', receipt)
    preview('--binding', default)
    assert 'does not match' in preview('--binding', receipt, '--bids', study / 'bids', success=False)
    assert 'does not match' in preview('--binding', default, '--bids', dataset, success=False)
    assert seen == [1, 1, 1] and not (study / '03-imaging').exists()
    assert not (study / '02-bids/current.json').exists()
    local = study / '02-bids/revised-binding'
    cli(prepare, study, '--bids', dataset, '--binding-dir', local)
    preview()
    preview('--bids', dataset)
    default.rename(default.with_suffix('.saved'))
    assert 'Incomplete Step 4A' in preview(success=False)
    preview('--binding', local / receipt.name)
    assert seen == [1, 1, 1, 1, 1, 1]
    assert not (study / '03-imaging').exists()
    plan, = imaging.cohort_plans(receipt, None)
    folder = study / '03-imaging'
    folder.mkdir()
    imaging.settings(folder / 'cohort.json', dict(receipt=receipt, sha256=sha(receipt), epi_keys=[plan['epi_key']]))
    preview()
    assert 'differs' in preview('--binding', local / receipt.name, success=False)
    Path(plan['epi']['BIDS_JSON_PATH']).write_text('{}')
    assert 'changed after binding' in preview(success=False)
    assert seen == [1, 1, 1, 1, 1, 1, 1]
    assert not (folder / 'preprocessing.yaml').exists()


def test_pair_layout_is_independent_of_nifti_directory_name(tmp_path):
    study = tmp_path / 'study'
    study_inputs(study)
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    default = study / 'nifti_from_dicom'
    make_existing_original(tmp_path, default)
    custom = tmp_path / 'MRI after conversion'
    legacy = study / 'Original'
    shutil.copytree(default, custom)
    shutil.copytree(default, legacy)
    first = study / 'bids'
    cli('🔴03-bids/code/02_00_prepare_bids.py', first)
    assert len(list(default.glob('*/*/*'))) == 4
    repeated = study / 'second-copy'
    cli('🔴03-bids/code/02_00_prepare_bids.py', study, '--bids', repeated)
    outputs = [first, repeated]
    for name, nifti in [('external', custom.relative_to(tmp_path)), ('older', legacy)]:
        output = study / name
        cli('🔴03-bids/code/02_00_prepare_bids.py', study, nifti, '--bids', output)
        outputs.append(output)
    def acquisitions(root):
        return {p.relative_to(root): sha(p) for p in root.glob('sub-*/ses-*/*/*') if p.is_file()}
    expected = acquisitions(first)
    assert len(expected) == 4
    assert {p.parts[:2] for p in expected} == {('sub-999S9999', 'ses-EPII200T1I100')}
    assert all(acquisitions(output) == expected for output in outputs)


@pytest.mark.parametrize('arguments', [
    ('original',), ('nifti',), ('convert',), ('bind',), ('--legacy-date-sessions',), ('--original', 'chosen'),
    ('--nifti-dir', 'chosen'), ('--philips-nfq', 'NFQ.csv'), ('--mayo-qc', 'MAYO_GO2.csv'), ('--binding-dir', 'output'),
    ('--selection', 'selection.json'), ('--dicom', 'download'),
])
def test_step_3_rejects_other_stage_actions_and_options(tmp_path, arguments):
    result = cli('🔴03-bids/code/02_00_prepare_bids.py', tmp_path, *arguments, success=False)
    assert result.returncode == 2
    assert not (tmp_path / '02-bids').exists()


@pytest.mark.parametrize(('arguments', 'message'), [
    (('bind', 'chosen'), 'chosen'), (('chosen', '--dicom', 'download'), '--dicom'),
])
def test_unusable_nifti_path_is_rejected(tmp_path, arguments, message):
    study = tmp_path / 'study'
    study.mkdir()
    result = cli('🔴03-bids/code/02_00_prepare_bids.py', study, *arguments, success=False)
    assert message in result.stderr
    assert not (tmp_path / 'chosen').exists()
    assert not (study / 'bids').exists()


def test_step4a_terminal_verifies_binding_before_success(tmp_path, monkeypatch, capsys):
    pytest.importorskip('rich')
    study = tmp_path / 'Study [A]'
    study_inputs(study)
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    original = study / 'Original'
    make_existing_original(tmp_path, original)
    cli('🔴03-bids/code/02_00_prepare_bids.py', study, original)
    entry = LAB / '🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py'
    output = study / 'Custom preparation'
    monkeypatch.setattr(sys, 'argv', [str(entry), str(study), '--step-dir', str(output)])
    monkeypatch.setattr(sys.stdout, 'isatty', lambda: True)
    monkeypatch.setenv('TERM', 'xterm-256color')
    runpy.run_path(str(entry), run_name='__main__')
    text = capsys.readouterr().out
    assert 'ADNI Pipeline | Step 4A' in text and str(output) in text
    assert text.index('1/1 EPIs (100%)') < text.index('ready pairs verified') < text.index('Success')
    (output / 'binding/05.execution-plans.json').write_text('[]')
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(entry), run_name='__main__')
    assert exc.value.code == 1
    text = capsys.readouterr().out
    assert 'Failed' in text and 'Success' not in text and 'Saved to' not in text


@pytest.mark.parametrize('identity', ['complete', 'missing_uid', 'wrong_uid'])
def test_existing_original_to_bids(tmp_path, identity):
    study = tmp_path / 'private study'
    study_inputs(study)
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    original = study / 'Original'
    source_hashes = make_existing_original(tmp_path, original, identity)
    managed = study / '02-bids/rawdata'
    cli('🔴03-bids/code/02_00_prepare_bids.py', managed, original)
    assert all(sha(path) == digest for path, digest in source_hashes.items())
    moved = {p: sha(p) for p in managed.glob('sub-*/ses-*/*/*') if p.is_file()}
    assert not (managed / 'sourcedata').exists()
    images = [digest for p, digest in moved.items() if p.name.endswith('.nii.gz')]
    assert sorted(images) == sorted(digest for p, digest in source_hashes.items() if p.name.endswith('.nii.gz'))
    source_epi, = original.glob('*/EPI/*I200.json')
    source_t1, = original.glob('*/T1/*I100.json')
    bold, = managed.glob('sub-*/ses-*/func/*.json')
    raw = json.loads(source_epi.read_text())
    assert 'TaskName' not in raw and 'ImageID' not in raw
    published = dict(raw, ADNISubjectID='999_S_9999', ImageID='200', StudyDate='2020-01-01', TaskName='rest',
                    MatchedT1ImageID='100')
    assert json.loads(bold.read_text()) == published
    t1, = managed.glob('sub-*/ses-*/anat/*.json')
    assert json.loads(t1.read_text()) == dict(json.loads(source_t1.read_text()),
                                              ADNISubjectID='999_S_9999', ImageID='100', StudyDate='2020-01-01',
                                              MatchedFMRIImageID='200')
    assert not (managed / 'task-rest_bold.json').exists()
    assert not (managed / 'participants.tsv').exists()
    bind = cli('🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', managed, success=identity == 'complete')
    assert all(sha(path) == digest for path, digest in moved.items())
    binding = study / 'Step04A_preparation/binding'
    if identity != 'complete':
        assert 'SeriesInstanceUID' in bind.stderr
        assert not (binding / '07.binding-receipt.json').exists()
        assert not (binding / '05.execution-plans.json').exists()
        return
    assert 'Verified pairs: 1' in bind.stdout
    plan, = json.loads((binding / '05.execution-plans.json').read_text())
    effective = Path(plan['epi']['BIDS_JSON_PATH'])
    assert effective == bold
    assert json.loads(effective.read_text()) == published
    assert all(sha(path) == digest for path, digest in source_hashes.items())


def test_incomplete_preparation_never_falls_back_to_step3(tmp_path):
    study = tmp_path.resolve()
    bids = study / 'bids'
    assert common.preparation_receipt(study, bids) is None
    binding = study / 'Step04A_preparation/binding'
    binding.mkdir(parents=True)
    with pytest.raises(ValueError, match='Incomplete Step 4A'):
        common.preparation_receipt(study, bids)
    binding.rmdir()
    custom = study / 'custom preparation'
    custom.mkdir()
    config = custom / 'settings.json'
    config.write_text(json.dumps(dict(step4a=True, bids_roots=[str(bids)])))
    with pytest.raises(ValueError, match='Incomplete Step 4A'):
        common.preparation_receipt(study, bids)
    (custom / '07.binding-receipt.json').write_text('{}')
    config.write_text('{}')
    with pytest.raises(ValueError, match='Invalid Step 4A'):
        common.preparation_receipt(study, bids)


def test_named_dataset_only_uses_per_scan_metadata(tmp_path, imaging, monkeypatch, capsys):
    study = tmp_path / 'study'
    study_inputs(study)
    make_existing_original(tmp_path, study / STEP2_DIR)
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    cli('🔴03-bids/code/02_00_prepare_bids.py', study / STEP2_DIR)
    dataset = study / STEP3_DIR
    task = dataset / 'task-rest_bold.json'
    participants = dataset / 'participants.tsv'
    assert not task.exists() and not participants.exists()
    for file in (task, participants):
        file.write_text('ignored dataset-level file')
    prepare = '🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py'
    participant = dataset / 'sub-999S9999/sub-999S9999_mapping.json'
    (study / 'Step01_selection/2.selected-data/07.run-manifest.json').write_text('{}')
    shutil.rmtree(study / STEP2_DIR)
    direct, _ = imaging.inputs.step3_inputs(dataset, None, 'on')
    assert direct['inputs']['sub-999S9999_mapping'] == dict(path=str(participant), sha256=sha(participant))
    assert direct['plans'][0]['phase'] != 'unknown'
    saved = participant.read_bytes()
    participant.write_text(json.dumps(dict(json.loads(saved), selection=None)))
    with pytest.raises(ValueError, match='Participant record changed'):
        imaging.inputs.step3_inputs(dataset, None, 'on')
    participant.write_bytes(saved)
    cli(prepare, dataset)
    receipt = study / 'Step04A_preparation/binding/07.binding-receipt.json'
    proof = json.loads(receipt.read_text())
    assert 'task_metadata' not in proof['inputs']
    assert not (study / '02-bids').exists()
    plans = imaging.cohort_plans(receipt, None)
    proof['inputs']['task_metadata'] = dict(path=str(task), sha256=sha(task))
    older = tmp_path / 'older-binding.json'
    older.write_text(json.dumps(proof))
    task.unlink()
    participants.unlink()
    cli(prepare, study)
    assert plans == imaging.cohort_plans(receipt, None) == imaging.cohort_plans(older, None)
    args = SimpleNamespace(study=study, bids=dataset, binding=None, pairs=None)
    folder = study / 'Step04B_preprocessing-fMRIPrep'
    assert imaging.preprocessing_inputs(args, folder, {}, 'on', 'on')[:2] == (receipt, plans)
    with pytest.raises(ValueError, match='No Step 4A receipt matches'):
        common.preparation_receipt(study, tmp_path / 'different dataset')
    (study / 'license.txt').touch()
    entry = LAB / '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py'
    monkeypatch.setattr(imaging, 'allocate_stage', lambda *a, **kw: {'jobs': 1})
    monkeypatch.setattr(sys, 'argv', [str(entry), str(dataset), '--dry-run'])
    runpy.run_path(str(entry), run_name='__main__')
    assert str(receipt) in capsys.readouterr().out and not folder.exists()
    cli(prepare, study, '--binding-dir', study / 'Second preparation')
    with pytest.raises(ValueError, match='Multiple Step 4A receipts.*--binding'):
        imaging.preprocessing_inputs(args, folder, {}, 'on', 'on')
    prior = dict(receipt=str(receipt), sha256=sha(receipt), epi_keys=[plans[0]['epi_key']])
    assert imaging.preprocessing_inputs(args, folder, prior, 'on', 'on')[:2] == (receipt, plans)
    args.binding = receipt
    assert imaging.preprocessing_inputs(args, folder, {}, 'on', 'on')[:2] == (receipt, plans)
    sidecar, = dataset.glob('sub-*/ses-*/func/*_task-rest_bold.json')
    sidecar.write_text('{}')
    with pytest.raises(ValueError, match='changed'):
        imaging.cohort_plans(older, None)


@pytest.mark.parametrize('legacy', [False, True])
def test_step4a_copied_participants_use_only_step3_records(tmp_path, imaging, legacy_step3, legacy):
    study = tmp_path / 'study'
    study_inputs(study)
    make_existing_original(tmp_path, study / STEP2_DIR)
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    copied = tmp_path / 'processing'
    dataset = copied / STEP3_DIR
    participant = 'sub-999S9999'
    shutil.copytree(study / STEP3_DIR / participant, dataset / participant)
    if legacy:
        legacy_step3(dataset / participant)
    direct, _ = imaging.inputs.step3_inputs(dataset, None, 'on')
    record = direct['inputs']['record_' + participant]
    name = 'subject.json' if legacy else participant + '_mapping.json'
    assert record == dict(path=str(dataset / participant / name), sha256=sha(dataset / participant / name))
    assert direct['plans'][0]['phase'] != 'unknown'
    prepare = '🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py'
    target = copied / 'Step04A_preparation/999_S_9999'
    current = target / '999_S_9999_preparation.json'
    old = target / 'subject.json'
    assert 'Verified pairs: 1' in cli(prepare, copied, '--bids', dataset).stdout
    assert current.is_file() and not old.exists()
    saved = current.read_bytes()
    if legacy:
        current.rename(old)
    assert 'Verified pairs: 1' in cli(prepare, copied, '--bids', dataset).stdout
    assert (old if legacy else current).read_bytes() == saved
    assert not (current if legacy else old).exists()
    receipt = copied / 'Step04A_preparation/binding/07.binding-receipt.json'
    plans = imaging.cohort_plans(receipt, None, dataset)
    assert [p['epi_image_id'] for p in plans] == ['200']
    assert not (dataset / 'dataset_description.json').exists()
    subject = dataset / participant / ('subject.json' if legacy else participant + '_mapping.json')
    subject.unlink()
    with pytest.raises(ValueError, match='File unavailable'):
        imaging.cohort_plans(receipt, None, dataset)


def test_current_conversion_uses_bids_alongside_legacy_rawdata(tmp_path):
    study = tmp_path / 'study'
    study_inputs(study)
    original = study / 'Original'
    make_existing_original(tmp_path, original)
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    legacy = study / '02-bids/rawdata'
    legacy.mkdir(parents=True)
    description = legacy / 'dataset_description.json'
    description.write_text('{"Name":"Historical BIDS","BIDSVersion":"1.10.0"}')

    cli('🔴03-bids/code/02_00_prepare_bids.py', study, original)
    assert description.read_text() == '{"Name":"Historical BIDS","BIDSVersion":"1.10.0"}'
    assert list(legacy.iterdir()) == [description]
    assert (study / STEP3_DIR / 'sub-999S9999/ses-EPII200T1I100').is_dir()
    assert 'Verified pairs: 1' in cli('🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', study).stdout


def test_standalone_original_without_stage_one(tmp_path):
    study = tmp_path / 'study'
    original = study / 'nifti_from_dicom'
    source_hashes = make_existing_original(tmp_path, original)
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    assert all(sha(path) == digest for path, digest in source_hashes.items())
    mapping = json.loads((study / 'bids/sub-999S9999/sub-999S9999_mapping.json').read_text())
    session, = mapping['Sessions']
    for scan in (session['FMRI'], session['T1']):
        assert sha(study / 'bids' / (scan['BIDSStem'] + '.nii.gz')) == source_hashes[original / (scan['OriginalStem'] + '.nii.gz')]
        source_json = original / (scan['OriginalStem'] + '.json')
        assert sha(source_json) == scan['OriginalJSONSHA256'] == source_hashes[source_json]
    prepare = '🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py'
    assert '07.run-manifest.json' in cli(prepare, study, success=False).stderr
    assert not (study / 'Step04A_preparation/binding').exists()
    study_inputs(study, earlier=False)
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    assert 'Verified pairs: 1' in cli(prepare, study).stdout


def test_historical_original_requires_independent_evidence(tmp_path):
    study = tmp_path / 'study'
    original = study / 'Original'
    make_existing_original(tmp_path, original)
    managed = study / '02-bids/rawdata'
    subprocess.run([sys.executable, LAB / 'legacy/migration/code/convert_date_sessions.py',
                    original, managed], check=True)
    assert not (study / '02-bids/current.json').exists()
    for kind, modality in [('anat', 'T1'), ('func', 'EPI')]:
        converted, = managed.glob(f'sub-ADNI999S9999/ses-20200101/{kind}/*.nii.gz')
        source, = original.glob(f'999_S_9999/{modality}/*.nii.gz')
        assert sha(converted) == sha(source)
        assert converted.with_suffix('').with_suffix('.json').is_file()
    cli('🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', study, success=False)
    study_inputs(study, earlier=False)
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    assert 'independent --evidence' in cli('🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', study, success=False).stderr
    verified = cli('🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', study, '--evidence', tmp_path / 'hashes.csv')
    assert 'Verified pairs: 1' in verified.stdout


def test_harmonize_existing_finalization_audit_and_fit(tmp_path):
    pytest.importorskip('neuroCombat')
    records = [archive(tmp_path, profile(), index) for index in range(16)]
    cfg = json.loads(config(tmp_path, records).read_text())
    final = tmp_path / 'finalizations/reviewed'
    final.mkdir(parents=True)
    for name in ['final_qc_master.tsv', 'summary.json']:
        (tmp_path / name).rename(final / name)
    args = ['--inclusion', cfg['inclusion_dir'], '--final-qc', final / 'final_qc_master.tsv', '--scanners', cfg['scanner_map']]
    assert 'audit_passed' in cli('🔴09-harmonization/code/07_00_harmonize.py', tmp_path, 'audit', *args).stdout
    assert 'fitted' in cli('🔴09-harmonization/code/07_00_harmonize.py', tmp_path, 'fit', *args).stdout
    assert (tmp_path / 'Step09_harmonization/fit/fc.npz').is_file()
    table = final / 'final_qc_master.tsv'
    rows = read(table)
    rows[0]['config_id'] = 'different'
    write(table, rows)
    assert 'one XCP-D configuration' in cli('🔴09-harmonization/code/07_00_harmonize.py', tmp_path, 'audit', *args, success=False).stderr


@pytest.mark.parametrize('separate', [False, True])
def test_study_routes_visit_to_its_own_execution_records(tmp_path, separate):
    from support.pipeline._xcpd_review import XcpdReview
    from support.start._step_paths import register_step

    app = XcpdReview()
    app.cfg = {'verified_case_archives': True}
    if separate:
        root = register_step(tmp_path, 'Step04B', tmp_path / 'Preprocessed scans')
        app.root = register_step(tmp_path, 'Step05', tmp_path / 'Denoised scans')
        app.cfg['preprocessing_root'] = str(root)
    else:
        app.root = root = tmp_path / '03-imaging'
    sub, ptid = 'ADNI999S9999', '999_S_9999'
    for iid, date in [('100', '20200101'), ('200', '20210101')]:
        pairid = f'EPI_{date}_MT1_{date}'
        case = root / 'cases' / ('I' + iid)
        pair = case / 'results' / ptid / pairid
        pair.mkdir(parents=True)
        identity = {}
        for stage in ['mriqc', 'fmriprep']:
            log = case / 'runs' / sub / 'logs' / f'x_{stage}_sub-{sub}_ses-{date}'
            log.mkdir(parents=True)
            identity[stage] = dict(started_at=date, runner_sha256=iid, image={'resolved': 'synthetic'})
            (log / 'run.json').write_text(json.dumps(dict(status='execution_completed_QC_required', exit_code=0,
                                                   input_unchanged=True, **identity[stage])))
        meta = dict(ptid=ptid, subject=sub, epi_image_id=iid, pair_id=pairid, execution_identity=identity,
                    delivery_status='processing_complete_QC_pending')
        (pair / 'pair_metadata.json').write_text(json.dumps(meta))
        link = root / 'results' / ptid / pairid
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(pair)
        assert app.verify_complete_pair(link)['epi_image_id'] == iid
    assert len(app.pairs()) == 2
    (log / 'run.json').write_text('{}')
    with pytest.raises(ValueError, match='Both stages'):
        app.verify_complete_pair(link)
    if separate:
        app.cfg['preprocessing_root'] = str(app.root)
        with pytest.raises(ValueError, match='recorded preprocessing folder'):
            app.pairs()


def test_finalize_requires_explicit_review(tmp_path):
    assert '--cohort-complete' in cli('🔴07-quality-control/code/06_00_review_cohort.py', tmp_path, 'finalize', success=False).stderr


@pytest.mark.parametrize('flags', [[], ['--max-jobs', '2'], ['--jobs', '2']])
def test_step4b_shares_slots_across_participants(tmp_path, imaging, monkeypatch, capsys, flags):
    from threading import Barrier, Lock
    from support.workflow import _imaging_scheduler as scheduler
    from test_imaging_scheduler import snapshot

    study = tmp_path / 'study'
    original = study / STEP2_DIR
    make_existing_original(tmp_path, original)
    for index in range(1, 4):
        ptid = f'999_S_{index:04d}'
        for source in (original / '999_S_9999').glob('*/*'):
            name = source.name.replace('999_S_9999', ptid).replace('_I100', f'_I10{index}').replace('_I200', f'_I20{index}')
            target = original / ptid / source.parent.name / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if source.suffix == '.json':
                meta = json.loads(source.read_text())
                meta['SeriesInstanceUID'] += f'.{index}'
                target.write_text(json.dumps(meta))
            else:
                shutil.copyfile(source, target)
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    (study / 'license.txt').touch()
    output = study / 'Step04B_preprocessing-fMRIPrep'
    entry = LAB / '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py'
    batch = imaging.template('local_batch.seeded.example.json')
    digests = dict(zip(batch['preprocessing_template']['images'].values(), batch['pinned_images'].values()))
    monkeypatch.setattr(imaging, 'ensure_docker_ready', lambda: None)
    monkeypatch.setattr(imaging.gate, 'backend', lambda: SimpleNamespace(image_record=lambda tag: dict(resolved=digests[tag])))
    monkeypatch.setattr(scheduler, 'registry', lambda: tmp_path / 'leases')
    monkeypatch.setattr(scheduler, 'POLL_SECONDS', .01)
    monkeypatch.setattr(scheduler.resources, 'probe', lambda *a: snapshot(study, cpus=8, gib=48))
    argv = [str(entry), str(study), *flags]
    monkeypatch.setattr(sys, 'argv', [*argv, '--dry-run'])
    runpy.run_path(str(entry), run_name='__main__')
    text = capsys.readouterr().out
    preview = json.loads(text[text.index('{'):])
    assert preview['resources']['concurrent_jobs'] == 2
    assert preview['resources']['available_jobs'] == (2 if '--jobs' in flags else 1)
    assert not output.exists()

    active, completed = set(), set()
    lock = Lock()
    overlap = Barrier(2, timeout=3)

    def worker(plan, folder, receipt, config, *args, **kwargs):
        ptid = plan['ptid']
        assert folder == output / ptid / '.execution/Step04B'
        assert receipt.parent == config.parent == folder
        assert yaml.safe_load(config.read_text())['resources']['cpus'] == 4
        assert json.loads((folder / 'cohort.json').read_text())['epi_keys'] == [plan['epi_key']]
        with lock:
            assert ptid not in active | completed
            active.add(ptid)
            assert len(active) <= 2
            pilot = '--jobs' not in flags
            must_overlap = len(completed) == int(pilot)
        if must_overlap:
            overlap.wait()
        link = imaging.pair_link(folder, plan)
        link.parent.mkdir(parents=True)
        link.symlink_to(folder)
        with lock:
            active.remove(ptid)
            completed.add(ptid)
        return link

    def verify(folder, *, persist=True):
        assert folder.parents[1].name in completed
        return {'pairs': [str(folder)]}

    monkeypatch.setattr(imaging, 'run_case', worker)
    monkeypatch.setattr(imaging, 'verified_handoff', verify)
    monkeypatch.setattr(sys, 'argv', argv)
    runpy.run_path(str(entry), run_name='__main__')
    assert completed == {p.name for p in original.iterdir()}
    assert not scheduler.inspect_leases()
    runpy.run_path(str(entry), run_name='__main__')
    assert not scheduler.inspect_leases()


def test_step4b_restarts_one_subject_without_republishing_another(tmp_path):
    study = tmp_path / 'study'
    original = study / STEP2_DIR
    make_existing_original(tmp_path, original)
    for source in list((original / '999_S_9999').glob('*/*')):
        name = source.name.replace('999_S_9999', '998_S_8888').replace('_I100', '_I101').replace('_I200', '_I201')
        target = original / '998_S_8888' / source.parent.name / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.suffix == '.json':
            meta = json.loads(source.read_text())
            meta.pop('SliceTiming', None)
            source.write_text(json.dumps(meta))
            meta['SeriesInstanceUID'] += '.2'
            target.write_text(json.dumps(meta))
        else:
            shutil.copyfile(source, target)
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    shutil.rmtree(original)
    command = '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py'
    cli(command, study)
    root = study / 'Step04B_preprocessing-fMRIPrep'
    first, second = root / '999_S_9999', root / '998_S_8888'
    assert set(root.iterdir()) == {first, second}
    for target, other in ((first, second), (second, first)):
        record = (target / '.execution/Step04B/step3-inputs.json').read_text()
        assert target.name in record and other.name not in record
        assert other.name.replace('_', '') not in record
    saved = (first / '999_S_9999_preprocessing.json').stat().st_mtime_ns
    shutil.rmtree(second)
    cli(command, study)
    assert (second / 'images/I201.json').is_file()
    assert (first / '999_S_9999_preprocessing.json').stat().st_mtime_ns == saved
    assert not list(study.glob('shared-*'))


def test_step5_checks_isolated_inputs_after_original_binding_removed(imaging, tmp_path):
    from support.pipeline._preprocessed_pairs import verified_handoff
    from support.start._step_paths import processing_subject, register_processing, postprocessing_pair
    from support.pipeline._xcpd_review import XcpdReview

    ptid = '001_S_0001'
    with processing_subject(ptid):
        folder = register_processing(tmp_path, 'Step04B')
        post = register_processing(tmp_path, 'Step05')
    prep = imaging.template('local_batch.seeded.example.json')['preprocessing_template']
    (folder / 'preprocessing.yaml').write_text(yaml.safe_dump(prep))
    plan = dict(subject='ADNI001S0001', session='01', ptid=ptid, date='2000-01-01',
                epi_image_id='1', t1_image_id='11', epi_key='key1',
                epi={'MRI_STUDY_DATE': '2000-01-01'}, t1={'MRI_STUDY_DATE': '2000-01-01'})
    pp = imaging.settings(tmp_path / 'plans.json', [plan])
    receipt = imaging.settings(tmp_path / 'binding.json', {'outputs': {'plans': {'path': pp, 'sha256': sha(pp)}}})
    imaging.settings(folder / 'cohort.json', dict(receipt=receipt, sha256=sha(receipt), epi_keys=['key1']))
    runtime = imaging.case_path(folder, plan) / 'pair/processing'
    intake = runtime / 'results/step5/intake_decisions.tsv'
    intake.parent.mkdir(parents=True)
    intake.write_text('sub\tses\tstrict_upstream_eligible\nsub-ADNI001S0001\tses-01\tFalse\n')
    cfg = dict(prep, binding_receipt=str(receipt), binding_receipt_sha256=sha(receipt),
               runtime=str(runtime), epi_key='key1',
               runs=[dict(subject=plan['subject'], session='01', ptid=ptid, bold_image_id='1', t1_image_id='11')])
    (runtime.parent / 'verified-config.yaml').write_text(yaml.safe_dump(cfg))
    expected = imaging.verified_handoff(folder)
    pp.unlink()
    receipt.unlink()
    assert verified_handoff(folder) == expected
    app = XcpdReview()
    app.root, app.config_id = post, 'test'
    pair = folder / 'results' / ptid / 'visit'
    stage = app.stage_dir(pair)
    assert stage == postprocessing_pair(post, pair) / 's10/test'
    stage.mkdir(parents=True)
    (stage / 'archive_ready.json').touch()
    shutil.rmtree(post.parents[2])
    assert not stage.exists() and not (pair / 's10').exists()
    assert verified_handoff(folder) == expected
    (folder / 'verified-inputs.json').write_text('{}')
    with pytest.raises(ValueError, match='execution record changed'):
        verified_handoff(folder)


def test_step4b_external_participant_folders_without_dataset_description(tmp_path, imaging):
    source = tmp_path / 'source study'
    output = tmp_path / 'output study'
    output.mkdir()
    make_existing_original(tmp_path, source / STEP2_DIR)
    cli('🔴03-bids/code/02_00_prepare_bids.py', source)
    dataset = source / STEP3_DIR
    assert not (dataset / 'dataset_description.json').exists()
    subject = dataset / 'sub-999S9999/sub-999S9999_mapping.json'
    args = SimpleNamespace(study=output, bids=dataset, pairs=None, binding=None,
                           epi_correction='off', slice_timing_correction='off')
    destination = output / 'Step04B_preprocessing-fMRIPrep'
    for current in (True, False):
        if not current:
            data = json.loads(subject.read_text())
            subject.write_text(json.dumps({k: data[k] for k in ('SubjectID', 'BIDSSubjectID', 'Sessions')}))
        (ptid, (_, plans, record, _)), = imaging.participant_inputs(args, destination, {})
        assert ptid == '999_S_9999' and len(plans) == 1
        assert record['bids_root'] == str(dataset)
        assert ('record_sub-999S9999' in record['inputs']) == current
        assert record['inputs'][subject.stem]['sha256'] == sha(subject)
        assert 'description' not in record['inputs']
        assert not (dataset / 'dataset_description.json').exists()
        assert not destination.exists()
    sidecar, = dataset.glob('sub-*/ses-*/func/*.json')
    sidecar.write_text('{}')
    with pytest.raises(ValueError, match='JSON differs'):
        list(imaging.participant_inputs(args, destination, {}))


def test_preprocessing_worker_reports_live_phases_without_changing_stdout(imaging):
    script = """import os, sys
fd = int(sys.argv[-1])
for phase in ('intake', 'mriqc', 'fmriprep', 'verify'):
    os.write(fd, (phase + '\\n').encode())
"""
    stages = []
    imaging.run_observed([sys.executable, '-c', script], dict(check=True), stages.append)
    assert stages == ['intake', 'mriqc', 'fmriprep', 'verify']


def test_step4b_live_timer_and_log_are_session_specific(tmp_path, monkeypatch):
    pytest.importorskip('rich')
    from support.start import _console

    clock = [10]
    monkeypatch.setattr(_console, 'time', SimpleNamespace(
        monotonic=lambda: clock[0], time=lambda: 1, strftime=time.strftime, gmtime=time.gmtime))
    plans = [dict(ptid='999_S_9999', epi_key=i, epi_image_id=i, t1_image_id='100') for i in ('200', '201')]
    display = _console.SessionDisplay(plans, {p['epi_key']: tmp_path / p['epi_key'] for p in plans})
    display.waiting(['memory'])
    clock[0] += 12
    assert 'memory' in display.render().plain and '00:00:12' in display.render().plain
    display.transition('200', 'prepare')
    clock[0] += 5
    display.transition('200', 'mriqc')
    log = tmp_path / '200/attempt_mriqc_sub-999S9999_ses-test/console.log'
    log.parent.mkdir(parents=True)
    log.write_text('old message\n|\x1b[33m Processing BOLD\x1b[0m\n')
    clock[0] += 78
    output = display.render().plain
    assert '00:00:05  Preparing inputs' in output and '00:01:18  MRIQC' in output
    assert '00:01:35  Waiting for resources' in output
    assert 'Processing BOLD' in output and 'old message' not in output and '\x1b' not in output
    display.transition('200', 'fmriprep')
    assert 'Processing BOLD' not in display.render().plain


def test_xcpd_live_independent_runs(monkeypatch):
    pytest.importorskip('rich')
    from support.start import _console
    clock = [100]
    monkeypatch.setattr(_console, 'time', SimpleNamespace(monotonic=lambda: clock[0]))
    row = dict(sub='sub-999S9999', ptid='999_S_9999', ses='ses-01', task='task-rest', run='run-01')
    other = dict(row, run='run-02')
    view = _console.XcpdDisplay([row, other])
    view.waiting(['memory'])
    assert 'memory' in view.render().plain
    clock[0] += 3
    for item in [row, other]:
        view.observe(item, 'container')
    node = '\x1b[32m[Node] Executing "denoise"\x1b[0m'
    view.observe(row, 'container', node)
    view.observe(other, 'container', '[Node] Executing "filter"')
    clock[0] += 12
    view.observe(row, 'container', node)
    view.observe(row, 'container', 'processing volumes')
    detail = view.tool_detail(view.run_key(row), 'container')
    assert '00:00:12 ago' in detail and 'denoise' in detail and 'processing volumes' in detail
    assert 'filter' not in detail and '\x1b' not in detail
    screen = view.render().plain
    assert all(label in screen for label in ('999_S_9999', 'run-01', 'run-02', 'filter', 'denoise'))
    view.observe(row, 'validate')
    screen = view.render().plain
    assert 'denoise' not in screen and 'filter' in screen and 'Validating outputs' in screen


def test_xcpd_live_log_reader_cleanup(monkeypatch):
    from threading import Event
    module = import_module('🔴05-postprocessing-XCP-D.code.internal.xcpd_integrated_qc._04_02_run_xcpd')
    ready = Event()
    clients = []
    popen = subprocess.Popen

    def launch(command, **kwargs):
        assert command == ['docker', 'logs', '--follow', '--tail', '1', 'synthetic']
        clients.append(popen([sys.executable, '-u', '-c', 'import time; print("[Node] test"); time.sleep(15)'], **kwargs))
        return clients[-1]

    def observe(row, stage, line):
        if row == {} and stage == 'container' and '[Node] test' in line:
            ready.set()

    monkeypatch.setattr(module.subprocess, 'Popen', launch)
    with module.follow_logs('synthetic', {}, None):
        assert not clients
    with pytest.raises(ValueError, match='cancel'):
        with module.follow_logs('synthetic', {}, observe):
            assert ready.wait(4)
            raise ValueError('cancel')
    assert clients[0].poll() is not None and clients[0].stdout.closed
