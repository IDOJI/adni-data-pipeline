"""New fixed-seed batches; original live batch source and registries stay frozen."""
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.workflow import _imaging_resources as imaging_resources
from support.workflow import _seed_policy as seed_policy

base = seed_policy.load_backend(Path(__file__).with_name('_00_05_local_batch.py'), 'seeded_local_batch')
original_module, original_prepare, original_config = base.module, base.prepare, base.config


def config(path):
    cfg = original_config(path)
    seed = seed_policy.require(cfg['preprocessing_template'])
    if cfg['xcpd_resources']['omp_nthreads'] != 1:
        raise ValueError('Seeded XCP-D requires omp_nthreads: 1')
    template = {**base.read(cfg['xcpd_template']), 'resources':cfg['xcpd_resources'], **cfg.get('reference_xcpd', {})}
    if seed_policy.require(template) != seed:
        raise ValueError('Preprocessing and XCP-D must share the configured seed')
    return cfg


def module(name, relative):
    if relative == '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/internal/bids_identity/_02_21_prepare_pair.py':
        relative = '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/optional/sessionwise/02_22_prepare_seeded_pair.py'
    if relative == '🔴05-postprocessing-XCP-D/code/internal/xcpd_integrated_qc/_04_02_run_xcpd.py':
        relative = '🔴05-postprocessing-XCP-D/code/optional/xcpd_integrated_qc/04_01_seeded_xcpd.py'
    return original_module(name, relative)


def bind_prepared_routes(root):
    """Rebind only freshly prepared, never executed routes before first dispatch."""
    root = Path(root)
    registry_path = root/'config/continuation.json'
    registry = base.read(registry_path)
    for route in registry['subjects'].values():
        if list(Path(route['runtime']).glob('logs/**/run.json')):
            raise ValueError('Cannot rebind a previously executed route')
        backend = base.LAB/'🔴04-preprocessing-fMRIPrep/b-preprocessing/code/optional/sessionwise/03_03_run_seeded_session.py'
        route.update(backend=str(backend), backend_sha256=base.sha(backend))
    base.save(registry_path, registry)
    manifest_path = root/'control/manifest.json'
    manifest = base.read(manifest_path)
    manifest['registry_sha256'] = base.sha(registry_path)
    manifest['seed_policy'] = seed_policy.identity()
    base.save(manifest_path, manifest)


def configure_resources(cfg, participant_count):
    if 'resources' in cfg.get('reference_xcpd', {}):
        raise ValueError('Remove reference_xcpd.resources to use automatic resource allocation.')
    plan = imaging_resources.allocate(
        imaging_resources.docker_capacity(), max_jobs=min(cfg['max_subjects'], participant_count),
        max_cpus=cfg.get('max_cpus'), max_memory_gib=cfg.get('max_memory_gib'),
    )
    cfg.pop('auto_resources')
    cfg['resource_plan'] = plan
    cfg['preprocessing_template']['resources'].update(imaging_resources.tool_resources(plan, 'workflow_memory_mb'))
    cfg['xcpd_resources'].update(imaging_resources.tool_resources(plan, 'mem_mb'))
    cfg['cpu_quota'] = plan['cpus_per_job']


def prepare(path):
    cfg = config(path)
    allocator = configure_resources if cfg.get('auto_resources') is True else None
    result = original_prepare(path, configure_resources=allocator)
    bind_prepared_routes(cfg['root'])
    if allocator is not None:
        frozen = base.read(Path(cfg['root']) / 'config/batch.json')
        result['resource_plan'] = frozen['resource_plan']
    return result


base.config, base.module, base.prepare = config, module, prepare


def __getattr__(name):
    return getattr(base, name)


if __name__ == '__main__':
    base.main()
