"""Admit independent acquisitions to a measured Docker and storage budget."""
from collections import deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager
import fcntl
import json
import math
import os
from pathlib import Path
import socket
import stat
import subprocess
import tempfile
import time

from support.workflow import _imaging_resources as resources


GIB = resources.GIB
POLL_SECONDS = 20
BATCH_MEMORY_GIB = {'preprocess': 16, 'postprocess': 8}


def registry():
    # Use one directory per local account even when Slurm jobs have different TMPDIRs.
    return Path('/tmp') / f'adni-imaging-slots-{os.getuid()}'


def check_registry(path):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError(f'Expected a private scheduler directory owned by this account at {path}')


@contextmanager
def admission_lock():
    path = registry()
    path.mkdir(mode=0o700, exist_ok=True)
    check_registry(path)
    with (path / 'admission.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def live_leases(clean=False):
    """The kernel releases an abandoned lease when its scheduler exits."""
    path = registry()
    if not path.exists():
        return []
    check_registry(path)
    leases = []
    for file in path.glob('slot-*.json'):
        try:
            with file.open() as stream:
                try:
                    fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    leases.append(json.load(stream))
                else:
                    if clean:
                        file.unlink(missing_ok=True)
        except FileNotFoundError:
            continue
    return leases


def inspect_leases():
    path = registry()
    if not path.exists():
        return []
    check_registry(path)
    try:
        lock = (path / 'admission.lock').open()
    except FileNotFoundError:
        return []
    with lock:
        fcntl.flock(lock, fcntl.LOCK_SH)
        return live_leases()


def owned_by(workload, directories):
    return any(Path(p).is_relative_to(d) for p in workload['writes'] for d in resources.path_list(directories))


def available(snap, leases, max_cpus, max_memory_gib, candidate=None, *, manual=False):
    capacity = min(snap['cpu_limits'].values()), min(snap['memory_limits'].values())
    cpu_budget, memory_gib = resources.budget(capacity, reserve_headroom=not manual)
    engine_cpu, engine_memory = cpu_budget, memory_gib * GIB
    # A transient host idle sample must not freeze a lower CPU quota into a study.
    host_memory = snap['host_available_memory']
    held_disk = {}
    reserved_cpu = reserved_memory = 0
    external_count = 0
    unassigned = list(snap['workloads'])
    for lease in leases:
        matched = [w for w in unassigned if owned_by(w, lease.get('storage', lease['path']))]
        unassigned = [w for w in unassigned if w not in matched]
        used_cpu = sum(w['cpu_used'] for w in matched)
        used_memory = sum(w['memory_used'] for w in matched)
        reserved_cpu += lease['cpus']
        reserved_memory += lease['memory']
        engine_cpu -= max(used_cpu, lease['cpus'])
        engine_memory -= max(used_memory, lease['memory'])
        # The host's live available capacity already excludes what was consumed.
        host_memory -= max(0, lease['memory'] - used_memory)
        for device, size in lease['disks'].items():
            held_disk[device] = held_disk.get(device, 0) + size
    for work in unassigned:
        if owned_by(work, candidate):
            # Reattach a persisted Docker attempt using its original reservation.
            host_memory += work['memory_used']
            continue
        external_count += 1
        engine_cpu -= work['cpus']
        engine_memory -= work['memory']
        host_memory -= work['memory'] - work['memory_used']
    if max_cpus is not None:
        engine_cpu = min(engine_cpu, max_cpus - reserved_cpu)
    if max_memory_gib is not None:
        engine_memory = min(engine_memory, max_memory_gib * GIB - reserved_memory)
    if not manual:
        engine_memory = min(engine_memory, host_memory)
    return dict(cpu=max(0, engine_cpu), memory=max(0, engine_memory),
                disk={d: max(0, s['free'] - held_disk.get(d, 0)) for d, s in snap['disks'].items()},
                external_containers=external_count)


def disk_floor(device, plan):
    return min(1, plan['disk_floor_gib']) if device.get('cache_only') else plan['disk_floor_gib']


def slot_limits(free, snap, plan, disks, pending, max_jobs, lease_count, demand):
    limits = {'pending': pending,
              'CPU': int(free['cpu'] // demand[0]),
              'memory': int(free['memory'] // demand[1]),
              'job limit': max(0, max_jobs - lease_count)}
    for device, remaining in free['disk'].items():
        limits['disk ' + snap['disks'][device]['paths'][0]] = max(
            0, (remaining - disk_floor(snap['disks'][device], plan) * GIB) // disks[device])
    slots = min(limits.values())
    return slots, [key for key, limit in limits.items() if limit == slots]


def frozen_limits(fixed):
    if 'cpus_per_job' in fixed:
        return fixed['cpus_per_job'], fixed['memory_gib_per_job']
    # Docker CLI memory flags use binary units even for a bare 'g'.
    value = str(fixed['docker_memory']).strip().lower()
    if value and value[-1] in 'kmgt':
        value += 'ib'
    return fixed['cpus'], math.ceil(resources.byte_size(value) / GIB)


def profile_id(stage, plan):
    return [stage, socket.gethostname(), plan['cpus_per_job'], plan['memory_gib_per_job']]


def read_profile(folder, stage, plan):
    path = folder / 'resources' / (stage + '-profile.json')
    if path.is_file():
        profile = json.loads(path.read_text())
        if profile['profile_id'] == profile_id(stage, plan):
            return profile
    return {}


def disk_demand(plan, snap, profile):
    # Preserve the startup minimum. Add 25% to the measured high-water mark.
    peaks = profile.get('disk_growth_bytes', {})
    return {d: max((1 if info.get('cache_only') else plan['scratch_gib_per_job']) * GIB,
                   math.ceil(peaks.get(d, 0) * 1.25)) for d, info in snap['disks'].items()}


def compute_demand(plan, profile, free):
    """Reserve the CPU quota exactly once and account for host memory overhead."""
    cpu, memory = plan['cpus_per_job'], plan['memory_gib_per_job'] * GIB
    if plan.get('jobs') is not None:
        return cpu, memory
    # The first job runs alone. Without a measured memory peak, each job
    # uses the container limit within the reserved headroom.
    peak_memory = profile.get('peak_memory_bytes', 0)
    if not peak_memory and plan.get('max_memory_gib') is None:
        return cpu, memory
    mem_estimate = math.ceil(peak_memory * 1.25) if peak_memory > 0 else memory * 2
    return cpu, max(memory, min(mem_estimate, int(free['memory'])))


def automatic_quota(stage, pending, limit, cpus, gib, free, max_memory_gib):
    """Size the first wave from current resources, including a viable minimum for a waiting plan."""
    if cpus < 1:
        raise ValueError('Imaging needs an allocation of at least one full CPU.')
    if gib < resources.MIN_MEMORY_GIB:
        raise ValueError(f'Imaging needs at least {resources.MIN_MEMORY_GIB} GiB after headroom and allocation caps.')
    sizing_cpu = min(cpus, int(free['cpu'])) if free['cpu'] >= 1 else cpus
    sizing_gib = min(gib, int(free['memory'] // GIB))
    if sizing_gib < resources.MIN_MEMORY_GIB:
        # Step 4B can start at the minimum as soon as RAM becomes available.
        sizing_gib = resources.MIN_MEMORY_GIB if stage == 'preprocess' else gib
    auto_jobs = min(limit, max(1, pending), max(1, sizing_cpu // resources.TARGET_BATCH_CPUS),
                    max(1, sizing_gib // BATCH_MEMORY_GIB[stage]))
    auto_jobs = resources.balanced_jobs(sizing_cpu, auto_jobs)
    job_cpu = sizing_cpu // auto_jobs
    job_gib = sizing_gib // auto_jobs
    if max_memory_gib is not None:
        job_gib = min(resources.MAX_JOB_MEMORY_GIB, job_gib)
        if auto_jobs > 1:
            job_gib = min(job_gib, BATCH_MEMORY_GIB[stage])
    return job_cpu, job_gib


def allocate_stage(stage, folder, pending, *, max_cpus=None, max_memory_gib=None, max_jobs=None, jobs=None,
                   scratch=None, cache=None, fixed_resources=None, disk_floor_gib=20, scratch_gib_per_job=12):
    """Read-only plan. Frozen tool quotas survive re-planning on a different machine."""
    if stage not in ('preprocess', 'postprocess'):
        raise ValueError('Unknown imaging stage.')
    if type(pending) is not int or pending < 0:
        raise ValueError('pending must be a nonnegative acquisition count.')
    if max_jobs is not None and (type(max_jobs) is not int or max_jobs < 1):
        raise ValueError('max_jobs must be a positive integer.')
    manual = jobs is not None
    if manual and (type(jobs) is not int or jobs < 1 or stage != 'preprocess' or max_jobs is not None):
        raise ValueError('--jobs requires a positive integer for preprocessing and cannot be used with --max-jobs.')
    if type(disk_floor_gib) is not int or disk_floor_gib < 0 or type(scratch_gib_per_job) is not int or scratch_gib_per_job < 1:
        raise ValueError('Use a nonnegative disk floor and a positive per-job disk reserve in GiB.')
    folder = Path(folder)
    snap = resources.probe(folder, scratch, cache)
    leases = inspect_leases()
    ceiling = min(snap['cpu_limits'].values()), min(snap['memory_limits'].values())
    if ceiling[0] < 1:
        raise ValueError('Imaging needs an allocation of at least one full CPU.')
    cpus, gib = resources.budget(ceiling, max_cpus, max_memory_gib, reserve_headroom=not manual)
    limit = jobs or max_jobs or max(pending, 1)
    free = available(snap, leases, max_cpus, max_memory_gib, manual=manual)
    if fixed_resources:
        job_cpu, job_gib = frozen_limits(fixed_resources)
    elif manual:
        slots = max(1, min(limit, pending))
        if cpus < slots or gib // slots < resources.MIN_MEMORY_GIB:
            raise ValueError(f'--jobs {jobs} needs at least 1 CPU and {resources.MIN_MEMORY_GIB} GiB per '
                             f'concurrent pair. The allocation has {cpus} CPUs and {gib} GiB.')
        job_cpu = cpus // slots
        job_gib = gib // slots
        if max_memory_gib is not None:
            job_gib = min(resources.MAX_JOB_MEMORY_GIB, job_gib)
    else:
        job_cpu, job_gib = automatic_quota(stage, pending, limit, cpus, gib, free, max_memory_gib)
    if type(job_cpu) is not int or type(job_gib) is not int or min(job_cpu, job_gib) < 1:
        raise ValueError('Invalid frozen imaging CPU or memory quota.')
    if job_cpu > cpus or job_gib > gib:
        raise ValueError('The frozen imaging allocation exceeds current CPU or memory capacity or user limits.')
    concurrency = min(limit, pending, cpus // job_cpu, gib // job_gib)
    if manual and concurrency < min(jobs, pending):
        raise ValueError(f'--jobs {jobs} exceeds the current CPU or memory capacity at the saved limits of '
                         f'{job_cpu} CPUs and {job_gib} GiB per pair. The concurrency limit is {concurrency}.')
    plan = dict(cpus_per_job=job_cpu, memory_gib_per_job=job_gib, concurrent_jobs=concurrency,
                jobs=jobs, max_jobs=max_jobs, max_cpus=max_cpus, max_memory_gib=max_memory_gib,
                docker_cpus=snap['cpu_limits']['docker'], docker_memory_bytes=snap['memory_limits']['docker'],
                host_physical_cpus=snap.get('host_physical_cpus'),
                cpu_limits=snap['cpu_limits'], memory_limits=snap['memory_limits'], disks=snap['disks'],
                disk_floor_gib=disk_floor_gib, scratch_gib_per_job=scratch_gib_per_job,
                available_cpus=free['cpu'], available_memory_bytes=free['memory'],
                active_reservations=len(leases), external_containers=free['external_containers'])
    profile = read_profile(folder, stage, plan)
    demand = compute_demand(plan, profile, free)
    slots, reasons = slot_limits(free, snap, plan, disk_demand(plan, snap, profile), pending,
                                 max_jobs or (pending + len(leases)), len(leases), demand)
    if manual and slots > concurrency:
        slots, reasons = concurrency, ['requested concurrency']
    if not manual and not profile and slots > 1:
        slots, reasons = 1, ['first acquisition calibration']
    plan.update(available_jobs=slots, limiting_factors=reasons, calibrated=bool(profile),
                reserved_cpus_per_job=demand[0], reserved_memory_bytes_per_job=demand[1])
    return plan


def used_bytes(path):
    if not path or not Path(path).exists():
        return 0
    # Count allocated blocks once per hard link on the job's own filesystem.
    result = subprocess.run(['du', '-skx', str(path)], capture_output=True, text=True)
    # Temporary workflow files can disappear during a walk.
    size = result.stdout.split(maxsplit=1)
    return int(size[0]) * 1024 if size and size[0].isdigit() else 0


def disk_samples(roots):
    """Measure each case-private tree once, including work placed on another mount."""
    groups = {}
    for root in sorted(set(map(Path, roots)), key=lambda p: len(p.parts)):
        if not root.exists():
            continue
        group = groups.setdefault(str(root.stat().st_dev), [])
        if not any(root.is_relative_to(parent) for parent in group):
            group.append(root)
    return {d: sum(used_bytes(path) for path in group) for d, group in groups.items()}


def note(path, **fields):
    with path.open('a') as stream:
        stream.write(json.dumps(dict(timestamp=time.time(), **fields), allow_nan=False) + '\n')


def install_profile(folder, stage, profile):
    with tempfile.NamedTemporaryFile(mode='w', dir=folder, delete=False) as stream:
        json.dump(profile, stream, allow_nan=False)
        temp = Path(stream.name)
    temp.replace(folder / (stage + '-profile.json'))


def lease_for(path, plan, disks, *, storage=None, demand=None):
    lease = tempfile.NamedTemporaryFile(mode='w', dir=registry(), prefix='slot-', suffix='.json', delete=False)
    try:
        fcntl.flock(lease, fcntl.LOCK_EX)
        cpu, memory = demand or (plan['cpus_per_job'], plan['memory_gib_per_job'] * GIB)
        json.dump(dict(path=path, storage=storage or resources.path_list(path), cpus=cpu, memory=memory,
                       disks=disks), lease)
        lease.flush()
    except BaseException:
        release(lease)
        raise
    return lease


def release(lease):
    Path(lease.name).unlink(missing_ok=True)
    lease.close()


def run_jobs(stage, folder, items, plan, worker, *, max_cpus=None, max_memory_gib=None, max_jobs=None,
             scratch=None, cache=None, job_path=None, job_storage=None, profile_ok=lambda outcome: True,
             progress=None, prepare_first=None, on_wait=None):
    """Remeasure before dispatch. For a new Step 4B run, save the quota at first admission."""
    started = time.monotonic()
    items = list(items)
    if not items:
        return []
    if prepare_first is not None and (stage != 'preprocess' or plan.get('jobs') is not None):
        raise ValueError('Only automatic preprocessing can defer its first allocation.')
    folder = Path(folder)
    target = folder / 'resources'
    target.mkdir(parents=True, exist_ok=True)
    events = target / (stage + '-schedule.jsonl')
    profile = read_profile(folder, stage, plan)
    manual = plan.get('jobs') is not None
    warmup = not manual and not profile
    max_cpus = max_cpus if max_cpus is not None else plan.get('max_cpus')
    max_memory_gib = max_memory_gib if max_memory_gib is not None else plan.get('max_memory_gib')
    max_jobs = max_jobs if max_jobs is not None else plan.get('max_jobs')
    paths = [str(Path(job_path(item)).resolve()) if job_path else None for item in items]
    storage = [[str(Path(p).resolve()) for p in resources.path_list(job_storage(item) if job_storage else None)]
               for item in items]
    for roots, path in zip(storage, paths):
        if path and path not in roots:
            roots.append(path)
    if job_path and len(set(paths)) != len(paths):
        raise ValueError('Multiple imaging jobs share a working directory.')
    outputs = [None] * len(items)
    pending = deque(range(len(items)))
    active = {}
    blocked = set()
    completed = validated = held = peak_active = 0
    previous = None
    # Automatic Step 4B can change the plan until its first reservation.
    limit = min(len(items), max_jobs or len(items))
    workers = limit if prepare_first is not None else plan['concurrent_jobs']
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        try:
            while pending or active:
                if progress:
                    progress(completed, len(items), validated, held, len(active))
                current_disks = [*resources.path_list(scratch)]
                if pending:
                    current_disks.extend(storage[pending[0]])
                # Sample the pilot's external scratch volumes even when the next
                # acquisition lives on a different device.
                if warmup and active:
                    measuring = next(iter(active.values()))
                    current_disks.extend(storage[measuring['index']])
                snap = resources.probe(folder, current_disks, cache)
                capacity = min(snap['cpu_limits'].values()), min(snap['memory_limits'].values())
                cpus, gib = resources.budget(capacity, max_cpus, max_memory_gib, reserve_headroom=not manual)
                if prepare_first is None and (capacity[0] < 1 or cpus < plan['cpus_per_job']
                                              or gib < plan['memory_gib_per_job']):
                    raise ValueError('The frozen imaging allocation exceeds the current CPU or memory ceiling.')
                # Only the first successful acquisition needs a private disk walk.
                if warmup and active:
                    job = next(iter(active.values()))
                    matched = [w for w in snap['workloads'] if owned_by(w, storage[job['index']])]
                    job['cpu'] = max(job['cpu'], sum(w['cpu_used'] for w in matched))
                    job['memory'] = max(job['memory'], sum(w['memory_used'] for w in matched))
                    for d, size in disk_samples(storage[job['index']]).items():
                        job['growth'][d] = max(job['growth'].get(d, 0), size - job['start_size'].get(d, 0))
                    for d, before in job['start_free'].items():
                        if d in snap['disks']:
                            job['volume_growth'][d] = max(job['volume_growth'][d], before - snap['disks'][d]['free'])
                for future in list(active):
                    if not future.done():
                        continue
                    job = active.pop(future)
                    release(job['lease'])
                    result = future.result()
                    outputs[job['index']] = result
                    completed += 1
                    accepted = bool(profile_ok(result))
                    validated += int(accepted)
                    if not accepted and ((stage == 'preprocess' and result is None) or
                                         (stage == 'postprocess' and result == 'skipped_insufficient_time')):
                        held += 1
                    elapsed = time.monotonic() - job['start']
                    note(events, event='completed', index=job['index'], elapsed_seconds=elapsed, validated=accepted,
                         acquisitions_per_hour=completed * 3600 / max(time.monotonic() - started, .001))
                    if warmup and accepted:
                        warmup = False
                        # Other mounted cache/output volumes only expose their net
                        # change; use that conservative estimate on those volumes.
                        growth = job['volume_growth']
                        growth.update(job['growth'])
                        # A cached or held acquisition may finish without doing any work.
                        if job['cpu'] or job['memory'] or any(growth.values()):
                            profile = dict(profile_id=profile_id(stage, plan), peak_cpus=job['cpu'],
                                           peak_memory_bytes=job['memory'], disk_growth_bytes=growth,
                                           elapsed_seconds=elapsed, acquisitions_per_hour=3600 / max(elapsed, .001))
                            install_profile(target, stage, profile)
                if not pending:
                    if active:
                        wait(active, timeout=POLL_SECONDS, return_when=FIRST_COMPLETED)
                    continue
                candidate = paths[pending[0]]
                if warmup and active and job_storage:
                    snap = dict(snap, disks=resources.disk_devices(folder, [*resources.path_list(scratch),
                                                                            *storage[pending[0]]], cache))
                disks = disk_demand(plan, snap, profile)
                baseline = disk_samples(storage[pending[0]]) if warmup and not active else {}
                with admission_lock():
                    leases = live_leases(clean=True)
                    if candidate and any(lease['path'] == candidate for lease in leases):
                        raise ValueError(f'An imaging job already owns {candidate}')
                    free = available(snap, leases, max_cpus, max_memory_gib, storage[pending[0]], manual=manual)
                    if prepare_first is not None:
                        job_cpu, job_gib = automatic_quota(stage, len(pending), limit, cpus, gib, free, max_memory_gib)
                        plan.update(cpus_per_job=job_cpu, memory_gib_per_job=job_gib,
                                    concurrent_jobs=min(limit, cpus // job_cpu, gib // job_gib),
                                    available_cpus=free['cpu'], available_memory_bytes=free['memory'])
                    demand = compute_demand(plan, profile, free)
                    slots, reasons = slot_limits(free, snap, plan, disks, len(pending),
                                                 max_jobs or (len(items) + len(leases)), len(leases), demand)
                    local_slots = max(0, plan['concurrent_jobs'] - len(active))
                    if local_slots < slots:
                        slots, reasons = local_slots, ['planned concurrency']
                    if warmup and slots > max(0, 1 - len(active)):
                        slots = max(0, 1 - len(active))
                        reasons = ['first acquisition calibration']
                    state = (slots, tuple(reasons), len(pending), len(active))
                    if on_wait is not None:
                        on_wait(reasons if not slots else [])
                    if state != previous:
                        previous = state
                        note(events, event='admission', available_slots=slots, active_jobs=len(active),
                             pending_jobs=len(pending), limiting_factors=reasons, available_cpus=free['cpu'],
                             available_memory_bytes=free['memory'], available_disk_bytes=free['disk'],
                             reserved_cpus_per_job=demand[0], reserved_memory_bytes_per_job=demand[1],
                             disk_bytes_per_job=disks, external_containers=free['external_containers'])
                        if progress is None:
                            print(f"{stage}: {slots} slot(s) available, {len(active)} running ({', '.join(reasons)}).",
                                  flush=True)
                    # Reserve one job atomically, then resample before admitting the next.
                    if slots:
                        blocked.clear()
                        index = pending.popleft()
                        lease = lease_for(candidate, plan, disks, storage=storage[index], demand=demand)
                        try:
                            if prepare_first is not None:
                                plan.update(available_jobs=slots, limiting_factors=reasons,
                                            reserved_cpus_per_job=demand[0], reserved_memory_bytes_per_job=demand[1])
                                prepare_first(plan)
                                prepare_first = None
                            future = pool.submit(worker, items[index])
                        except BaseException:
                            release(lease)
                            raise
                        active[future] = dict(index=index, lease=lease, path=candidate, start=time.monotonic(),
                                              start_size=baseline, growth={}, cpu=0., memory=0,
                                              start_free={d: s['free'] for d, s in snap['disks'].items()},
                                              volume_growth={d: 0 for d in snap['disks']})
                        peak_active = max(peak_active, len(active))
                        continue
                if job_storage and any(reason.startswith('disk ') for reason in reasons):
                    # Other acquisitions may have work on different volumes.
                    blocked.add(pending[0])
                    short = {d for d, remaining in free['disk'].items() if remaining <
                             disks[d] + disk_floor(snap['disks'][d], plan) * GIB}
                    for other in pending:
                        if other in blocked:
                            continue
                        volumes = resources.disk_devices(folder, [*resources.path_list(scratch), *storage[other]], cache)
                        if short.isdisjoint(volumes):
                            pending.remove(other)
                            pending.appendleft(other)
                            break
                    else:
                        other = None
                    if other is not None:
                        continue
                if not active and not leases and any(r.startswith('disk ') for r in reasons):
                    detail = ', '.join(f"{s['paths'][0]}: {s['free'] / GIB:.1f} GiB free, "
                                       f"{disks[d] / GIB + disk_floor(s, plan):.1f} GiB needed"
                                       for d, s in snap['disks'].items() if free['disk'][d] < disks[d] + disk_floor(s, plan) * GIB)
                    raise ValueError(f'Insufficient free disk to launch imaging. {detail}')
                if active:
                    wait(active, timeout=POLL_SECONDS, return_when=FIRST_COMPLETED)
                else:
                    time.sleep(POLL_SECONDS)
                blocked.clear()
        finally:
            # On failure let already-started workers finish before returning their slots.
            if active:
                wait(active)
                for job in active.values():
                    release(job['lease'])
    if progress:
        progress(completed, len(items), validated, held, 0)
    wall = time.monotonic() - started
    note(events, event='batch_completed', submitted_acquisitions=len(items), completed_acquisitions=completed,
         validated_acquisitions=validated, held_acquisitions=held, other_outcomes=completed - validated - held,
         planned_concurrency=plan['concurrent_jobs'], peak_active_jobs=peak_active, wall_seconds=wall,
         validated_acquisitions_per_hour=3600 * validated / wall if wall > 0 else None)
    return outputs
