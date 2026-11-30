"""Plan imaging limits from the Docker engine that will run the containers."""
import subprocess

GIB = 1 << 30
MIN_MEMORY_GIB = 8
TARGET_BATCH_MEMORY_GIB = 16
TARGET_BATCH_CPUS = 4
MAX_JOB_CPUS = 8
MAX_JOB_MEMORY_GIB = 32


def docker_capacity():
    try:
        result = subprocess.run(
            ['docker', 'info', '--format', '{{.OSType}} {{.NCPU}} {{.MemTotal}}'],
            capture_output=True, text=True, check=True, timeout=10,
        )
        system, cpus, memory_bytes = result.stdout.split()
        cpus, memory_bytes = int(cpus), int(memory_bytes)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise ValueError('Cannot read Docker CPU and memory capacity. Check docker info and the selected context.') from exc
    if system != 'linux' or cpus < 1 or memory_bytes < 1:
        raise ValueError('The Docker engine must report Linux containers and positive CPU and memory capacity.')
    return cpus, memory_bytes


def budget(capacity, max_cpus=None, max_memory_gib=None):
    cpus, memory_bytes = capacity
    # Leave a quarter of the engine's resources for the OS and other work.
    cpu_budget = max(1, cpus * 3 // 4)
    memory_budget = memory_bytes * 3 // (4 * GIB)
    for name, value in [('max_cpus', max_cpus), ('max_memory_gib', max_memory_gib)]:
        if value is not None and (type(value) is not int or value < 1):
            raise ValueError(f'{name} must be a positive integer.')
    if max_cpus is not None:
        cpu_budget = min(cpu_budget, max_cpus)
    if max_memory_gib is not None:
        memory_budget = min(memory_budget, max_memory_gib)
    return cpu_budget, memory_budget


def allocate(capacity, *, max_jobs=1, max_cpus=None, max_memory_gib=None):
    cpu_budget, memory_budget = budget(capacity, max_cpus, max_memory_gib)
    if memory_budget < MIN_MEMORY_GIB:
        raise ValueError(f'Imaging needs a memory budget of at least {MIN_MEMORY_GIB} GiB after reserving headroom. '
                         'Increase the memory available to Docker or check the supplied limit.')
    jobs = min(max_jobs, max(1, cpu_budget // TARGET_BATCH_CPUS),
               max(1, memory_budget // TARGET_BATCH_MEMORY_GIB))
    return dict(docker_cpus=capacity[0], docker_memory_bytes=capacity[1], concurrent_jobs=jobs,
                cpus_per_job=min(MAX_JOB_CPUS, cpu_budget // jobs),
                memory_gib_per_job=min(MAX_JOB_MEMORY_GIB, memory_budget // jobs))


def require_capacity(plan, capacity, max_cpus=None, max_memory_gib=None):
    cpu_budget, memory_budget = budget(capacity, max_cpus, max_memory_gib)
    jobs = plan['concurrent_jobs']
    if plan['cpus_per_job'] * jobs > cpu_budget or plan['memory_gib_per_job'] * jobs > memory_budget:
        raise ValueError('The frozen imaging allocation exceeds the available CPU or memory budget. '
                         'Restore that capacity or use a fresh runtime for a new allocation.')


def tool_resources(plan, memory_key):
    gib = plan['memory_gib_per_job']
    # Keep some container memory outside the workflow scheduler's estimates.
    return {'cpus': plan['cpus_per_job'], 'docker_memory': f'{gib}g', memory_key: gib * 768}


def describe(plan):
    return (f"Imaging resources: {plan['cpus_per_job']} CPUs and {plan['memory_gib_per_job']} GiB "
            f"per container, up to {plan['concurrent_jobs']} concurrent job(s).")
