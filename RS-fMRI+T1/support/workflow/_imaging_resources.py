"""Measure the Docker engine, host allocation and filesystems used by imaging."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

GIB = 1 << 30
MIN_MEMORY_GIB = 8
TARGET_BATCH_MEMORY_GIB = 16
TARGET_BATCH_CPUS = 4
MAX_JOB_MEMORY_GIB = 32


def docker_versions():
    """Read the selected engine and client at launch. Desktop is optional on Linux."""
    try:
        raw = subprocess.check_output(['docker', 'version', '--format', '{{json .}}'],
                                      text=True, timeout=10, stderr=subprocess.DEVNULL)
        info = json.loads(raw)
        client, server = info['Client'], info['Server']
        platform = (server.get('Platform') or {}).get('Name', '')
        desktop = re.match(r'^Docker Desktop\s+([\w.+-]+)', platform)
        return dict(desktop=desktop.group(1) if desktop else None,
                    engine=server['Version'], cli=client['Version'])
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
        return dict(desktop=None, engine=None, cli=None)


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


def budget(capacity, max_cpus=None, max_memory_gib=None, *, reserve_headroom=True):
    cpus, memory_bytes = capacity
    if reserve_headroom:
        # Memory needs headroom. CPU scheduling can use the entire allocation.
        memory_bytes = memory_bytes * 3 // 4
    cpu_budget, memory_budget = cpus, memory_bytes // GIB
    for name, value in [('max_cpus', max_cpus), ('max_memory_gib', max_memory_gib)]:
        if value is not None and (type(value) is not int or value < 1):
            raise ValueError(f'{name} must be a positive integer.')
    if max_cpus is not None:
        cpu_budget = min(cpu_budget, max_cpus)
    if max_memory_gib is not None:
        memory_budget = min(memory_budget, max_memory_gib)
    return cpu_budget, memory_budget


def balanced_jobs(cpus, limit):
    """All workers share one frozen integer quota. Avoid stranding the remainder."""
    return next(n for n in range(min(cpus, limit), 0, -1) if cpus % n == 0)


def allocate(capacity, *, max_jobs=1, max_cpus=None, max_memory_gib=None):
    cpu_budget, memory_budget = budget(capacity, max_cpus, max_memory_gib)
    if memory_budget < MIN_MEMORY_GIB:
        raise ValueError(f'Imaging needs a memory budget of at least {MIN_MEMORY_GIB} GiB after reserving headroom. '
                         'Increase the memory available to Docker or check the supplied limit.')
    jobs = min(max_jobs, max(1, cpu_budget // TARGET_BATCH_CPUS),
               max(1, memory_budget // TARGET_BATCH_MEMORY_GIB))
    jobs = balanced_jobs(cpu_budget, jobs)
    return dict(docker_cpus=capacity[0], docker_memory_bytes=capacity[1], concurrent_jobs=jobs,
                cpus_per_job=cpu_budget // jobs,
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
    message = (f"Imaging resources: {plan['cpus_per_job']} CPUs and {plan['memory_gib_per_job']} GiB "
               f"per container, up to {plan['concurrent_jobs']} concurrent job(s).")
    if 'available_jobs' in plan:
        return f"{message} {plan['available_jobs']} available now ({', '.join(plan['limiting_factors'])})."
    return message


def byte_size(value):
    """Parse the SI and binary units printed by Docker stats."""
    match = re.fullmatch(r'(\d+(?:\.\d+)?)\s*([kmgt]?)(i?)(?:b)?', str(value).strip(), re.I)
    if not match:
        raise ValueError(f'Cannot parse Docker memory size {value!r}')
    number, prefix, binary = match.groups()
    power = ' kmgt'.index(prefix.lower() or ' ')
    return int(float(number) * (1024 if binary else 1000) ** power)


def docker_workloads():
    def docker(*args):
        try:
            return subprocess.run(['docker', *args], check=True, capture_output=True,
                                  text=True, timeout=15).stdout.strip()
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError('Cannot measure active Docker workloads. Check the selected Docker context.') from exc

    # A container may stop between stats and inspect. Ignore just that vanished
    # container, and still account for every container returned by inspect.
    stats = docker('stats', '--no-stream', '--no-trunc', '--format', '{{.ID}} {{.CPUPerc}} {{.MemUsage}}')
    rows = {}
    for line in stats.splitlines():
        identifier, cpu, memory, *_ = line.split()
        rows[identifier] = (float(cpu.rstrip('%')) / 100, byte_size(memory))
    if not rows:
        return []
    template = ('{{.Id}} {{.HostConfig.NanoCpus}} {{.HostConfig.CpuQuota}} {{.HostConfig.CpuPeriod}} '
                '{{.HostConfig.Memory}} {{json .Mounts}}')
    cmd = ['docker', 'inspect', '--format', template, *rows]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError('Cannot inspect active Docker workloads.') from exc
    if result.returncode and any('no such' not in line.lower() for line in result.stderr.splitlines()):
        raise ValueError('Cannot inspect active Docker workloads.')
    workloads = []
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        identifier, nano, quota, period, memory, mounts = line.split(maxsplit=5)
        cpu_used, memory_used = rows[identifier]
        quota_cpus = int(quota) / (int(period) or 100000)
        workloads.append(dict(cpu_used=cpu_used, memory_used=memory_used,
                              cpus=max(cpu_used, int(nano) / 1e9, quota_cpus), memory=max(memory_used, int(memory)),
                              writes=[m['Source'] for m in (json.loads(mounts) or []) if m.get('RW') and m.get('Source')]))
    return workloads


def _cgroup_limits():
    """Read cgroup v2 limits from the current group and its ancestors."""
    path = Path('/proc/self/cgroup')
    if not path.is_file():
        return [], [], []
    relative = next((line[3:] for line in path.read_text().splitlines() if line.startswith('0::')), None)
    base = Path('/sys/fs/cgroup')
    cpu, memory, available = [], [], []
    if relative is None or not (base / 'cgroup.controllers').is_file():
        return cpu, memory, available
    # A container's cgroup namespace can mount its own group at the root.
    group = (base / relative.lstrip('/')).resolve()
    groups = [group, *group.parents] if group.is_relative_to(base) else [base]
    for current in groups:
        if not current.is_relative_to(base):
            break
        if (current / 'cpu.max').is_file():
            quota, period = (current / 'cpu.max').read_text().split()
            if quota != 'max':
                cpu.append(int(quota) // int(period))
        if (current / 'memory.max').is_file():
            limit = (current / 'memory.max').read_text().strip()
            if limit != 'max':
                memory.append(int(limit))
                available.append(max(0, int(limit) - int((current / 'memory.current').read_text())))
    return cpu, memory, available


def path_list(value):
    if isinstance(value, (str, os.PathLike)):
        return [value]
    return list(value or [])


def disk_devices(folder, scratch=None, cache=None):
    disks = {}
    work_paths = [folder, *path_list(scratch)]
    for path in [*work_paths, *path_list(cache)]:
        anchor = Path(path).expanduser().resolve()
        while not anchor.exists():
            anchor = anchor.parent
        device = str(anchor.stat().st_dev)
        if device not in disks:
            usage = shutil.disk_usage(anchor)
            disks[device] = dict(paths=[], total=usage.total, free=usage.free, cache_only=True)
        if path in work_paths:
            disks[device]['cache_only'] = False
        disks[device]['paths'].append(str(Path(path).resolve()))
    return disks


def require_local_engine():
    endpoint = os.environ.get('DOCKER_HOST') if not os.environ.get('DOCKER_CONTEXT') else None
    if not endpoint:
        result = subprocess.run(['docker', 'context', 'inspect', '--format', '{{.Endpoints.docker.Host}}'],
                                capture_output=True, text=True, check=True, timeout=10)
        endpoint = result.stdout.strip()
    if not endpoint.startswith(('unix://', 'npipe://')):
        raise ValueError('Imaging must run on the Docker host to measure its mounted storage and available CPU/RAM. '
                         'Use the local Docker context or run this command on the remote host.')


def probe(folder, scratch=None, cache=None):
    import psutil

    require_local_engine()
    engine_cpus, engine_memory = docker_capacity()
    logical = psutil.cpu_count() or 1
    host = psutil.virtual_memory()
    cpu = {'docker': engine_cpus, 'host': logical}
    memory = {'docker': engine_memory, 'host': host.total}
    if hasattr(os, 'sched_getaffinity'):
        cpu['affinity'] = len(os.sched_getaffinity(0))
    cgroup_cpu, cgroup_memory, cgroup_available = _cgroup_limits()
    if cgroup_cpu:
        cpu['cgroup'] = min(cgroup_cpu)
    if cgroup_memory:
        memory['cgroup'] = min(cgroup_memory)
    for name in ('SLURM_CPUS_PER_TASK', 'SLURM_CPUS_ON_NODE'):
        if os.environ.get(name):
            # Slurm can append "(xN)" on homogeneous node groups.
            cpu[name] = int(os.environ[name].split('(')[0])
    local_cpus = min(cpu.values())
    for name, count in [('SLURM_MEM_PER_NODE', 1), ('SLURM_MEM_PER_CPU', local_cpus)]:
        if os.environ.get(name):
            limit = int(os.environ[name]) * (1 << 20) * count
            if limit > 0:  # Slurm uses zero to request all node memory.
                memory[name] = limit
    visible = os.sched_getaffinity(0) if hasattr(os, 'sched_getaffinity') else range(logical)
    busy = psutil.cpu_percent(interval=0.15, percpu=True)
    idle = sum(1 - busy[i] / 100 for i in visible if i < len(busy))
    return dict(cpu_limits=cpu, host_physical_cpus=psutil.cpu_count(logical=False), memory_limits=memory, host_idle_cpus=idle,
                host_available_memory=min(host.available, *cgroup_available) if cgroup_available else host.available,
                disks=disk_devices(folder, scratch, cache), workloads=docker_workloads())
