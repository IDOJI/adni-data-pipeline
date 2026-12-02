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
    ROOT / '03-preprocessing/code/sessionwise_preprocessing': (
        '03-imaging/sessionwise_preprocessing', 'run.py', 'run_seeded.py'),
    ROOT / '03-preprocessing/code/volume_workflow': (
        '03-imaging/volume_workflow', 'pipeline.py', 'pipeline_seeded.py'),
    ROOT / '04-postprocessing/code/xcpd_integrated_qc': (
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
    backend = core.session_backend(entry)
    backend.__file__ = str(receipt_path(entry))
    return backend


def __getattr__(name):
    return getattr(core, name)
