"""Seed propagation, frozen-run protection and real command-builder integration."""
import importlib.util
import json
from pathlib import Path
import sys
import tomllib

import pytest

LAB = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(LAB/'support/workflow'))
from support.workflow import _seed_policy as policy


def load(relative, name):
    return policy.load_backend(LAB/relative, name)


def arguments(stage):
    image = policy.MRIQC_IMAGE if stage == 'mriqc' else 'example@sha256:synthetic'
    args = ['docker', 'run', '--rm', '--env', 'OMP_NUM_THREADS=8', image,
            '/data', '/out', 'participant', '--omp-nthreads', '1', '--nprocs', '4']
    if stage != 'mriqc':
        args += ['--random-seed', '357']
    return args


@pytest.mark.parametrize('seed', [None, True, -1, 2**32, '357', 3.5])
def test_invalid_seed_fails_closed(seed):
    with pytest.raises(ValueError, match='integer'):
        policy.require({'seed_policy':policy.POLICY, 'random_seed':seed, 'resources':{'omp_nthreads':1}})


def test_new_run_examples_use_master_seed_1123():
    assert policy.DEFAULT_SEED == 1123
    for name in ('🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/local_batch.example.json', '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/local_batch.seeded.example.json',
                 '🔴05-postprocessing-XCP-D/code/xcpd_linc.example.json', '🔴05-postprocessing-XCP-D/code/xcpd_linc.seeded.example.json',
                 '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/volume_workflow/config.example.json',
                 '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/volume_workflow/config.seeded.example.json'):
        cfg = json.loads((LAB / name).read_text())
        cfg = cfg.get('preprocessing_template', cfg)
        if isinstance(cfg, str):
            cfg = json.loads((LAB / cfg).read_text())
        assert cfg['random_seed'] == policy.DEFAULT_SEED, name


def test_old_xcpd_policy_rejected_before_seed_runtime_creation(tmp_path):
    entry = LAB / '🔴05-postprocessing-XCP-D/code/xcpd_integrated_qc/_04_01_seeded_xcpd.py'
    backend = policy.xcpd_backend(entry)
    cfg = json.loads((LAB / '🔴05-postprocessing-XCP-D/code/xcpd_linc.seeded.example.json').read_text())
    cfg.pop('qc_policy_version')
    cfg['root'] = str(tmp_path / 'runtime')
    path = tmp_path / 'old.json'; path.write_text(json.dumps(cfg))
    with pytest.raises(ValueError, match='new run ID/runtime'):
        backend.Pipeline(path)
    assert not (tmp_path / 'runtime').exists()


def test_fmriprep_skullstripping_and_thread_environment(tmp_path):
    base = arguments('fmriprep')
    command = policy.docker(base, 'fmriprep', 357, tmp_path/'fresh')
    assert '--skull-strip-fixed-seed' in command
    assert 'OMP_NUM_THREADS=8' not in command
    for value in ['ANTS_RANDOM_SEED=357', 'PYTHONHASHSEED=357', 'OMP_NUM_THREADS=1',
                  'ITK_GLOBAL_DEFAULT_NUMBER_OF_THREADS=1', 'OPENBLAS_NUM_THREADS=1']:
        assert command.count(value) == 1
    assert command[command.index('--nprocs')+1] == '4'
    assert '--skull-strip-fixed-seed' not in base
    assert policy.docker(base, 'fmriprep', 357, tmp_path/'fresh') == command


def test_old_execution_seed_change_and_tampering_rejected(tmp_path):
    old = tmp_path/'old/logs/attempt/run.json'
    old.parent.mkdir(parents=True)
    old.write_text('{}')
    with pytest.raises(ValueError, match='Historical execution'):
        policy.docker(arguments('fmriprep'), 'fmriprep', 357, tmp_path/'old')
    policy.freeze(tmp_path/'new', 357)
    with pytest.raises(ValueError, match='Seed policy changed'):
        policy.freeze(tmp_path/'new', 358)
    code, _, _ = policy.freeze(tmp_path/'new', 357)
    (code/'mriqc_bootstrap.py').write_text('tampered')
    with pytest.raises(ValueError, match='Frozen seed'):
        policy.freeze(tmp_path/'new', 357)


def test_mriqc_adapter_has_no_unsupported_cli_option(tmp_path):
    cmd = policy.docker(arguments('mriqc'), 'mriqc', 357, tmp_path)
    assert '--random-seed' not in cmd
    assert cmd[cmd.index('--entrypoint')+1] == '/opt/adni-seed/mriqc_bootstrap.py'
    assert cmd[cmd.index('/data')-1] == policy.MRIQC_IMAGE
    code, _, _ = policy.freeze(tmp_path, 357)
    assert (code/'mriqc_bootstrap.py').stat().st_mode & 0o111
    assert any('dst=/opt/adni-seed,readonly' in item for item in cmd)
    bad = arguments('mriqc')
    bad[bad.index(policy.MRIQC_IMAGE)] = 'mriqc@sha256:unreviewed'
    with pytest.raises(ValueError, match='audited image'):
        policy.docker(bad, 'mriqc', 357, tmp_path)
    boot = load('support/workflow/seed_runtime/mriqc_bootstrap.py', 'seed_test_boot')
    with pytest.raises(ValueError, match='audited image'):
        boot.transform(b'not the reviewed source')


def session_config(root):
    return {'runtime':str(root), 'seed_policy':policy.POLICY, 'random_seed':357,
            'resources':{'cpus':4, 'omp_nthreads':1, 'workflow_memory_mb':6000, 'docker_memory':'8g'},
            'output_spaces':['MNI152NLin6Asym:res-2'], 'freesurfer_license':'/external/license.txt',
            'work_revision':'fixed-seed-v1'}


def test_session_wrapper_and_legacy_builder_stay_separate(tmp_path):
    seeded = load('🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/_03_03_run_seeded_session.py', 'seed_test_session')
    legacy = load('🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/_03_04_run_session.py', 'seed_test_legacy')
    cfg = session_config(tmp_path/'new')
    case = {'subject':'ADNI999S9999', 'session':'20000101'}
    seeded_cmd, _ = seeded.command(cfg, 'fmriprep', case, 'example@sha256:test')
    legacy_cmd, _ = legacy.command(cfg, 'fmriprep', case, 'example@sha256:test')
    assert '--skull-strip-fixed-seed' in seeded_cmd and '--skull-strip-fixed-seed' not in legacy_cmd
    assert Path(seeded._backend.__file__).name == '_03_03_run_seeded_session.py'
    assert '--random-seed' not in seeded.command(cfg, 'mriqc', case, policy.MRIQC_IMAGE)[0]
    cfg['resources']['omp_nthreads'] = 2
    with pytest.raises(ValueError, match='omp_nthreads'):
        seeded.command(cfg, 'fmriprep', case, 'example@sha256:test')


@pytest.mark.parametrize('stage', ['mriqc', 'fmriprep'])
def test_seeded_session_uses_image_templateflow_defaults_and_keeps_seed_cli(tmp_path, monkeypatch, stage):
    seeded = load('🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/_03_03_run_seeded_session.py',
                  'seed_test_templateflow_' + stage)
    host_cache = tmp_path / 'host-templateflow-cache'
    host_cache.mkdir()
    (host_cache / 'host-only-marker').write_text('must not be mounted')
    monkeypatch.setenv('TEMPLATEFLOW_HOME', str(host_cache))
    cfg = session_config(tmp_path / 'runtime')
    case = {'subject': 'ADNI999S9999', 'session': '20000101'}

    command, _ = seeded.command(cfg, stage, case,
                                policy.MRIQC_IMAGE if stage == 'mriqc' else 'example@sha256:test')

    assert str(host_cache) not in ' '.join(command)
    assert not any('/templateflow' in arg for arg in command)
    assert not any(arg.startswith('TEMPLATEFLOW_HOME=') for arg in command)
    assert not any('dst=/templateflow' in arg for arg in command)
    if stage == 'mriqc':
        assert '--random-seed' not in command
        assert command[command.index('--entrypoint') + 1] == '/opt/adni-seed/mriqc_bootstrap.py'
    else:
        assert command[command.index('--random-seed') + 1] == '357'
        assert '--skull-strip-fixed-seed' in command
        assert 'ANTS_RANDOM_SEED=357' in command


@pytest.mark.parametrize('cpus,memory,count,expected', [
    (24, 64, 9, (3, 8, 16)),
    (24, 64, 2, (2, 12, 24)),
    (24, 31, 9, (1, 24, 23)),
    (4, 16, 9, (1, 4, 12)),
    (128, 256, 9, (4, 32, 32)),
])
def test_batch_sizes_slots_and_synchronizes_docker_quota(monkeypatch, cpus, memory, count, expected):
    batch = load('support/workflow/00_04_local_batch_seeded.py', 'seed_test_auto_batch')
    resources = batch.imaging_resources
    monkeypatch.setattr(resources, 'docker_capacity', lambda: (cpus, memory * resources.GIB))
    cfg = dict(auto_resources=True, max_subjects=5, preprocessing_template={'resources': {'omp_nthreads': 1}},
               xcpd_resources={'omp_nthreads': 1}, cpu_quota=1.5)
    slots, job_cpus, job_memory = expected
    batch.configure_resources(cfg, count)
    assert 'auto_resources' not in cfg
    assert cfg['cpu_quota'] == cfg['preprocessing_template']['resources']['cpus'] == cfg['xcpd_resources']['cpus'] == job_cpus
    assert cfg['xcpd_resources']['docker_memory'] == cfg['preprocessing_template']['resources']['docker_memory'] == f'{job_memory}g'
    controller = object.__new__(batch.Batch)
    controller.cfg = cfg
    assert controller.worker_limit() == slots
    cases = [{'subject': str(i)} for i in range(9)]
    states = {case['subject']: {'status': 'pending'} for case in cases}
    assert len(batch.select_pending(cases, states, {}, 200, set(), limit=controller.worker_limit())) == slots


def test_resource_probe_rejects_invalid_data_and_refuses_inadequate_memory(monkeypatch):
    resources = load('support/workflow/_imaging_resources.py', 'test_imaging_resources')
    from subprocess import CompletedProcess

    def docker(command, **kwargs):
        return CompletedProcess(command, 0, f'linux 2 {8 * resources.GIB}', '')

    monkeypatch.setattr(resources.subprocess, 'run', docker)
    with pytest.raises(ValueError, match='at least 8 GiB'):
        resources.allocate(resources.docker_capacity())
    monkeypatch.setattr(resources.subprocess, 'run', lambda command, **kw: CompletedProcess(command, 0, 'linux unknown', ''))
    with pytest.raises(ValueError, match='Cannot read Docker'):
        resources.docker_capacity()


def test_batch_rebinds_only_unexecuted_routes_and_selects_seeded_postprocessing(tmp_path):
    batch = load('support/workflow/00_04_local_batch_seeded.py', 'seed_test_batch')
    root = tmp_path/'batch'
    (root/'config').mkdir(parents=True)
    (root/'control').mkdir()
    registry = {'subjects':{'ADNI999S9999':{'runtime':str(root/'case'), 'backend':'old', 'backend_sha256':'old'}}}
    batch.base.save(root/'config/continuation.json', registry)
    batch.base.save(root/'control/manifest.json', {'registry_sha256':'old'})
    batch.bind_prepared_routes(root)
    new = batch.base.read(root/'config/continuation.json')
    assert new['subjects']['ADNI999S9999']['backend'].endswith('/_03_03_run_seeded_session.py')
    assert batch.base.read(root/'control/manifest.json')['registry_sha256'] == batch.base.sha(root/'config/continuation.json')
    post = batch.module('test_post', '🔴05-postprocessing-XCP-D/code/xcpd_integrated_qc/_04_02_run_xcpd.py')
    assert Path(post.__file__).name == '_04_01_seeded_xcpd.py'
    log = root/'case/logs/old/run.json'
    log.parent.mkdir(parents=True)
    log.write_text('{}')
    with pytest.raises(ValueError, match='previously executed'):
        batch.bind_prepared_routes(root)


def test_r_wrapper_requires_isotree_seed_support_and_new_output(tmp_path):
    r = load('support/workflow/_00_19_iqm_seeded.py', 'seed_test_r')
    cmd = r.command('/external/config.yaml', tmp_path/'new')
    expression = cmd[cmd.index('-e')+1]
    assert 'set.seed(1123)' in expression and 'iso_seed' in expression
    assert 'compat.R' not in expression
    (tmp_path/'existing').mkdir()
    (tmp_path/'existing/result.tsv').write_text('preserve')
    with pytest.raises(ValueError, match='new output'):
        r.command('/external/config.yaml', tmp_path/'existing')


def test_actual_session_receipt_cache_and_transport_include_seed_controls(tmp_path, monkeypatch):
    from types import SimpleNamespace
    seeded = load('🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/_03_03_run_seeded_session.py', 'seed_receipt_session')
    cfg = session_config(tmp_path/'run')
    case = {'subject':'ADNI999S9999', 'session':'20000101'}
    intake = Path(cfg['runtime'])/'results/step5/intake_decisions.tsv'
    intake.parent.mkdir(parents=True)
    intake.write_text('sub\tses\tstrict_upstream_eligible\nsub-ADNI999S9999\tses-20000101\tTrue\n')
    base = seeded._backend
    monkeypatch.setattr(base, 'image_record', lambda image: {'resolved':image})
    monkeypatch.setattr(base, 'selected_inputs', lambda *a: {'synthetic':'fixed'})
    monkeypatch.setattr(base, 'inspect_protocol', lambda *a: {'upstream_commit':'synthetic'})
    monkeypatch.setattr(base, 'add_timing', lambda *a: None)
    monkeypatch.setattr(base, 'refresh_safely', lambda *a: None)
    cfg['images'] = {'fmriprep':'example@sha256:synthetic'}
    commands = []
    seeded.subprocess = SimpleNamespace(STDOUT=-2, run=lambda argv, **kw: (commands.append(argv) or SimpleNamespace(returncode=0)))
    seeded.dump = base.dump
    seeded.run_stage(cfg, 'fmriprep', case, 'strict')
    records = list(Path(cfg['runtime']).glob('logs/*/run.json'))
    assert len(records) == 1 and len(commands) == 1
    record = json.loads(records[0].read_text())
    assert record['runner_sha256'] == policy.sha(seeded.__file__)
    assert '--skull-strip-fixed-seed' in record['command'] == commands[0]
    signatures = list(Path(cfg['runtime']).glob('work/**/.cache-signature.json'))
    assert json.loads(signatures[0].read_text())['command'] == commands[0]
    before = signatures[0].read_bytes()
    # A receipt without the version field remains valid when resuming with v2.
    previous = records[0].read_bytes()
    monkeypatch.setattr(base, 'inspect_protocol', lambda *a: {
        'upstream_commit': 'synthetic', 'protocol_source_version': 2,
        'uncommitted_documentation_files': ['code/README.md']})
    seeded.run_stage(cfg, 'fmriprep', case, 'strict')
    assert records[0].read_bytes() == previous and signatures[0].read_bytes() == before
    assert len(commands) == 2
    signatures[0].write_text('{}')
    with pytest.raises(ValueError, match='Cache identity differs'):
        seeded.run_stage(cfg, 'fmriprep', case, 'strict')
    signatures[0].write_bytes(before)
    cfg['random_seed'] = 358
    with pytest.raises(ValueError, match='Seed policy changed'):
        seeded.run_stage(cfg, 'fmriprep', case, 'strict')
    assert len(commands) == 2 and signatures[0].read_bytes() == before


def test_volume_and_xcpd_real_builders_propagate_fixed_seed(tmp_path):
    volume = load('🔴04-preprocessing-fMRIPrep/b-preprocessing/code/volume_workflow/03_20_seeded_volume_workflow.py', 'seed_volume')
    cfg = json.loads((LAB/'🔴04-preprocessing-fMRIPrep/b-preprocessing/code/volume_workflow/config.seeded.example.json').read_text())
    cfg['paths'] = {key:str(tmp_path/key) for key in volume.PATH_KEYS}
    cfg['fs_license'] = str(tmp_path/'license.txt')
    cfg['random_seed'] = 357
    run = {'subject':'999S9999', 'session':'M000'}
    config_path = tmp_path/'volume.json'
    config_path.write_text(json.dumps(cfg))
    cfg = volume.read_config(config_path)
    # The original executor writes a preparing receipt before building its command.
    preparing = Path(cfg['paths']['logs'])/'first/run.json'
    preparing.parent.mkdir()
    preparing.write_text('{"status":"preparing"}')
    args = volume.build_command(cfg, 'fmriprep', run)
    assert '--skull-strip-fixed-seed' in args and 'ANTS_RANDOM_SEED=357' in args
    args = volume.build_command(cfg, 'xcpd', run, 'example@sha256:synthetic')
    assert '--skull-strip-fixed-seed' not in args and 'PYTHONHASHSEED=357' in args
    post = load('🔴05-postprocessing-XCP-D/code/xcpd_integrated_qc/_04_01_seeded_xcpd.py', 'seed_xcpd')
    cfg = json.loads((LAB/'🔴05-postprocessing-XCP-D/code/xcpd_linc.seeded.example.json').read_text())
    cfg.update(random_seed=357, root=str(tmp_path/'post'), _config_id='synthetic', license='/external/license.txt', templateflow='/external/templateflow')
    row = {'sub':'sub-ADNI999S9999', 'ses':'ses-M000', 'task':'task-rest', 'source_pair':str(tmp_path/'pair')}
    args = post.command(cfg, row, tmp_path/'attempt', 'synthetic')
    assert args[args.index('--random-seed')+1] == '357'
    assert args[args.index('--omp-nthreads')+1] == '1'
    assert 'ANTS_RANDOM_SEED=357' in args
    target = args[args.index('--config-file') + 1]
    seed_file = Path(cfg['root']) / 'seed_policy/xcpd-seed.toml'
    assert f'{seed_file}:{target}:ro' in args
    assert tomllib.loads(seed_file.read_text()) == {'seeds': {'master': 357}}
    seed_file.write_text('[seeds]\nmaster = 1\n')
    with pytest.raises(ValueError, match='frozen configuration'):
        post.command(cfg, row, tmp_path/'attempt', 'synthetic')



def test_volume_refuses_historical_log_root_before_initializing_policy(tmp_path):
    volume = load('🔴04-preprocessing-fMRIPrep/b-preprocessing/code/volume_workflow/03_20_seeded_volume_workflow.py', 'seed_old_volume')
    cfg = json.loads((LAB/'🔴04-preprocessing-fMRIPrep/b-preprocessing/code/volume_workflow/config.seeded.example.json').read_text())
    cfg['paths'] = {key:str(tmp_path/key) for key in volume.PATH_KEYS}
    cfg['fs_license'] = str(tmp_path/'license.txt')
    cfg['random_seed'] = 357
    old = Path(cfg['paths']['logs'])/'old/run.json'
    old.parent.mkdir(parents=True)
    old.write_text('{}')
    path = tmp_path/'config.json'
    path.write_text(json.dumps(cfg))
    with pytest.raises(ValueError, match='Historical execution'):
        volume.read_config(path)
    assert not (old.parent.parent/'seed_policy').exists()


def test_guarded_entry_preserves_gates_and_selects_seeded_backend(tmp_path):
    gate = load('🔴04-preprocessing-fMRIPrep/b-preprocessing/code/bids_identity/_02_22_prepare_seeded_pair.py', 'seed_guard')
    assert Path(gate.backend().__file__).name == '_03_03_run_seeded_session.py'
    template = tmp_path/'template.yaml'
    template.write_text('random_seed: 357\nresources:\n  omp_nthreads: 1\n')
    with pytest.raises(ValueError, match='seed_policy'):
        gate.prepare(tmp_path/'missing-receipt', 'synthetic', tmp_path/'runtime', template)
    assert not (tmp_path/'runtime').exists()


def test_numbered_runner_records_current_seed_sources(tmp_path):
    import hashlib

    pair = LAB / '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing'
    sources = [pair / '_03_03_run_seeded_session.py', pair / '_03_04_run_session.py']
    expected = {str(path.relative_to(LAB)): policy.sha(path) for path in sources}
    digest = hashlib.sha256(json.dumps(expected, sort_keys=True).encode()).hexdigest()
    cfg = session_config(tmp_path / 'run')
    case = {'subject': 'ADNI999S9999', 'session': '20000101'}
    signatures = []
    for entry in (sources[0], sources[0].resolve()):
        command, _ = policy.session_backend(entry).command(cfg, 'fmriprep', case, 'example@sha256:test')
        assert f'ADNI_SEEDED_RUNNER_SHA256={digest}' in command
        signatures.append(command)
    assert signatures[0] == signatures[1]
    receipt = json.loads((tmp_path / f'run/seed_policy/records/fmriprep-{digest}.json').read_text())
    assert receipt['runner_sources'] == expected
