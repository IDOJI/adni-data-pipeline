"""Keep fixed-seed execution and cache identities stable across code moves."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import NamedTemporaryFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CORE = HERE / 'fixed_seed_v1/seed_policy.py'
spec = spec_from_file_location('adni_fixed_seed_v1', CORE)
core = module_from_spec(spec)
spec.loader.exec_module(core)

# The runtime freezes exactly these three files. The original policy remains
# byte-identical to the copy frozen in existing studies.
core.HERE = HERE


def runtime_files():
    return [CORE, *sorted((HERE / 'seed_runtime').glob('*.py'))]


core.runtime_files = runtime_files
original_docker = core.docker

def docker(argv, stage, seed, root, sources=()):
    command = original_docker(argv, stage, seed, root, sources)
    if stage != 'xcpd':
        return command
    # XCP-D 26.2.0 loads seeds.master from TOML but ignores the CLI's random_seed key.
    seed_file = Path(root).resolve() / 'seed_policy' / 'xcpd-seed.toml'
    contents = f'[seeds]\nmaster = {seed}\n'
    if not seed_file.exists():
        with NamedTemporaryFile(mode='w', dir=seed_file.parent, delete=False) as tmp:
            tmp.write(contents)
        Path(tmp.name).replace(seed_file)
    if seed_file.read_text() != contents:
        raise ValueError('XCP-D seed file differs from the frozen configuration')
    container_file = '/adni-xcpd-seed.toml'
    command[2:2] = ['-v', f'{seed_file}:{container_file}:ro']
    return [*command, '--config-file', container_file]


core.docker = docker


def session_backend(entry):
    entry = Path(entry).resolve()
    runner = entry.parents[2] / 'internal/sessionwise_preprocessing/_03_04_run_session.py'
    backend = core.load_backend(runner, 'seeded_session_backend')
    original_command, original_load = backend.command, backend.load

    def command(cfg, stage, case, image):
        seed = core.require(cfg)
        argv, work = original_command(cfg, stage, case, image)
        sources = [entry, runner]
        if cfg.get('work_root'):
            relative = work.relative_to(Path(cfg['runtime']) / 'work')
            managed_work = Path(cfg['work_root']) / relative
            managed_work.mkdir(parents=True, exist_ok=True)
            mount = argv.index(f'type=bind,src={work},dst=/work')
            argv[mount] = f'type=bind,src={managed_work},dst=/work'
            work = managed_work
            if stage == 'fmriprep':
                argv.extend(('--output-layout', 'bids'))
            sources.append(Path(__file__).resolve())
        return docker(argv, stage, seed, cfg['runtime'], sources), work

    def load(path):
        cfg = original_load(path)
        core.require(cfg)
        return cfg

    backend.command, backend.load = command, load
    backend.__file__ = str(entry)
    return backend


def volume_backend(entry):
    entry = Path(entry).resolve()
    base = core.load_backend(entry.with_name('_03_21_volume_workflow.py'), 'seeded_volume_backend')
    build, read = base.build_command, base.read_config

    def seeded_build(cfg, stage, run, image=None):
        seed = core.require(cfg, None)
        return docker(build(cfg, stage, run, image), stage, seed, cfg['paths']['logs'],
                      [entry, entry.with_name('_03_21_volume_workflow.py')])

    def seeded_read(path):
        cfg = read(path)
        seed = core.require(cfg, None)
        # Freeze before the original executor creates its first preparing receipt.
        core.freeze(cfg['paths']['logs'], seed)
        return cfg

    base.build_command, base.read_config = seeded_build, seeded_read
    return base


def xcpd_backend(entry):
    entry = Path(entry).resolve()
    runner = entry.parents[2] / 'internal/xcpd_integrated_qc/_04_02_run_xcpd.py'
    base = core.load_backend(runner, 'seeded_xcpd_backend')
    command, original_init = base.command, base.Pipeline.__init__

    def seeded_init(self, config_path):
        cfg = base.load(config_path)
        seed = core.require(cfg)
        base.validate_qc_policy(cfg)
        core.freeze(cfg['root'], seed)
        original_init(self, config_path)

    def seeded_command(cfg, row, attempt, name, create=True):
        return docker(command(cfg, row, attempt, name, create), 'xcpd', core.require(cfg), cfg['root'],
                      [entry, runner])

    base.Pipeline.__init__, base.command = seeded_init, seeded_command
    return base


def __getattr__(name):
    return getattr(core, name)
