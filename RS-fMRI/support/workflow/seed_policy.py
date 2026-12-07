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

# These are the historical relative filenames stored in the container command's
# seed receipt. Read the current source bytes using those same local aliases.
_SOURCE_PATHS = {
    ROOT / '04-preprocessing/code/sessionwise_preprocessing': (
        '03-imaging/sessionwise_preprocessing', 'run.py', 'run_seeded.py'),
    ROOT / '04-preprocessing/code/volume_workflow': (
        '03-imaging/volume_workflow', 'pipeline.py', 'pipeline_seeded.py'),
    ROOT / '05-postprocessing/code/xcpd_integrated_qc': (
        '03-imaging/xcpd_integrated_qc', 'pipeline.py', 'pipeline_seeded.py'),
}


def receipt_path(source):
    source = Path(source)
    target = source.resolve()
    family = _SOURCE_PATHS.get(target.parent)
    if family:
        directory, *names = family
        for name in names:
            historical = ROOT / directory / name
            if historical.resolve() == target:
                return historical
    return source


def docker(argv, stage, seed, root, sources=()):
    command = original_docker(argv, stage, seed, root, [receipt_path(path) for path in sources])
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
    backend = core.load_backend(entry.with_name('run.py'), 'seeded_session_backend')
    original_command, original_load = backend.command, backend.load

    def command(cfg, stage, case, image):
        seed = core.require(cfg)
        argv, work = original_command(cfg, stage, case, image)
        sources = [entry, entry.with_name('run.py')]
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
    backend.__file__ = str(receipt_path(entry))
    return backend


def __getattr__(name):
    return getattr(core, name)
