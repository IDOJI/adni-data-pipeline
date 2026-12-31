"""Synthetic worker, frozen settings, resource pressure and dispatch regression tests."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import threading
import time

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'workflow'))
from support.workflow import _imaging_resources as probe
from support.workflow import _imaging_scheduler as scheduler


GIB = probe.GIB


def snapshot(root, *, cpus=32, gib=96, disk=256, busy=()):
    device = str(root.stat().st_dev)
    return dict(cpu_limits={'host': cpus, 'docker': cpus}, memory_limits={'host': gib * GIB, 'docker': gib * GIB},
                host_idle_cpus=cpus, host_available_memory=gib * GIB, workloads=list(busy),
                disks={device: dict(paths=[str(root)], free=disk * GIB, total=512 * GIB)})


@pytest.fixture
def runtime(tmp_path, monkeypatch):
    state = snapshot(tmp_path)
    monkeypatch.setattr(probe, 'probe', lambda *args: state)
    monkeypatch.setattr(scheduler, 'registry', lambda: tmp_path / 'leases')
    monkeypatch.setattr(scheduler, 'POLL_SECONDS', .02)
    return tmp_path, state


def test_dry_run_mount_limit_and_compatibility(runtime):
    root, snap = runtime
    snap['disks']['other-device'] = dict(paths=['/scratch'], total=100 * GIB, free=29 * GIB)
    plan = scheduler.allocate_stage('preprocess', root, 4, fixed_resources={'cpus': 3, 'docker_memory': '8g'})
    assert (plan['cpus_per_job'], plan['memory_gib_per_job']) == (3, 8)
    assert plan['available_jobs'] == 0 and plan['limiting_factors'] == ['disk /scratch']
    assert not list(root.iterdir())
    with pytest.raises(ValueError, match='Insufficient free disk'):
        scheduler.run_jobs('preprocess', root, [1], plan, lambda _: pytest.fail('worker started'))
    with pytest.raises(ValueError, match='frozen'):
        scheduler.allocate_stage('preprocess', root, 4, max_cpus=2, fixed_resources=plan)


@pytest.mark.parametrize('initial, samples, expected', [
    (7, [7, 12], 12),
    (17, [10], 10),
    (7, [8], 8),
])
def test_step4b_sizes_first_reservation_from_live_ram(runtime, monkeypatch, initial, samples, expected):
    root, snap = runtime
    snap['memory_limits']['docker'] = 23 * GIB
    snap['host_available_memory'] = initial * GIB
    plan = scheduler.allocate_stage('preprocess', root, 1)
    if initial < probe.MIN_MEMORY_GIB:
        assert plan['available_jobs'] == 0
        assert plan['memory_gib_per_job'] == probe.MIN_MEMORY_GIB

    saved = []
    readings = iter(samples)

    def live_probe(*args):
        # After admission the scheduler may sample again while the worker finishes.
        memory = expected if saved else next(readings)
        return dict(snap, host_available_memory=memory * GIB)

    monkeypatch.setattr(probe, 'probe', live_probe)

    def worker(item):
        assert saved == [expected]
        lease, = scheduler.inspect_leases()
        assert lease['memory'] == expected * GIB
        return item

    assert scheduler.run_jobs('preprocess', root, [1], plan, worker,
                              prepare_first=lambda p: saved.append(p['memory_gib_per_job'])) == [1]
    assert not scheduler.inspect_leases()


@pytest.mark.parametrize('platform,desktop', [('Docker Desktop 4.90.0 (12345)', '4.90.0'),
                                             ('Docker Engine - Community', None)])
def test_docker_versions_from_active_engine_and_client(monkeypatch, platform, desktop):
    def version(args, **kwargs):
        assert args == ['docker', 'version', '--format', '{{json .}}']
        return json.dumps({'Client': {'Version': '29.1.0'},
                           'Server': {'Version': '29.7.2', 'Platform': {'Name': platform}}})

    monkeypatch.setattr(probe.subprocess, 'check_output', version)
    assert probe.docker_versions() == dict(desktop=desktop, engine='29.7.2', cli='29.1.0')


def test_engine_stats_and_reserved_resources(monkeypatch):
    def docker(args, **kwargs):
        if args[1] == 'stats':
            stdout = 'abcd 175.0% 2.5GiB / 8GiB\n'
        else:
            stdout = 'abcd 0 400000 100000 8589934592 [{"Source":"/case/visit/work","RW":true}]'
        return subprocess.CompletedProcess(args, 0, stdout, '')
    monkeypatch.setattr(probe.subprocess, 'run', docker)
    work, = probe.docker_workloads()
    assert work == dict(cpu_used=1.75, memory_used=2.5 * GIB, cpus=4, memory=8 * GIB, writes=['/case/visit/work'])


def test_deduplicate_reservations_and_recover_abandoned_leases(runtime):
    root, snap = runtime
    work = dict(cpu_used=2, memory_used=5 * GIB, cpus=4, memory=8 * GIB, writes=[str(root / 'visit/work')])
    snap['workloads'] = [work]
    with scheduler.admission_lock():
        lease = scheduler.lease_for(str(root / 'visit'), {'cpus_per_job': 4, 'memory_gib_per_job': 8}, {})
        try:
            leases = scheduler.live_leases()
            free = scheduler.available(snap, leases, 8, 24)
            assert len(leases) == 1 and free['cpu'] == 4 and free['memory'] == 16 * GIB
            assert free['external_containers'] == 0
        finally:
            lease.close()  # simulate abrupt scheduler exit: the lock, not PID reuse, controls ownership
        assert scheduler.live_leases(clean=True) == [] and not Path(lease.name).exists()
    external = scheduler.available(snap, [], 8, 24)
    assert (external['cpu'], external['external_containers']) == (8, 1)
    reattached = scheduler.available(snap, [], 8, 24, str(root / 'visit'))
    assert (reattached['cpu'], reattached['external_containers']) == (8, 0)


def test_first_acquisition_then_parallel_results_match_serial(runtime):
    root, snap = runtime
    running = 0
    peak = 0
    lock = threading.Lock()
    overlaps = []
    def measure(item):
        nonlocal running, peak
        with lock:
            running += 1
            peak = max(running, peak)
            overlaps.append((item, running))
        try:
            path = root / f'case-{item}'
            path.mkdir()
            (path / 'output').write_bytes(b'fixture' * (1024 + item))
            time.sleep(.09)
            return np.corrcoef(data[item], rowvar=False)
        finally:
            with lock:
                running -= 1

    data = np.random.default_rng(1123).normal(size=(5, 100, 6))
    plan = scheduler.allocate_stage('preprocess', root, 5, max_jobs=3)
    outputs = scheduler.run_jobs('preprocess', root, range(5), plan, measure, job_path=lambda i: root / f'case-{i}')
    assert overlaps[0] == (0, 1) and 2 <= peak <= 3
    for index, matrix in enumerate(outputs):
        np.testing.assert_array_equal(matrix, np.corrcoef(data[index], rowvar=False))
    events = [json.loads(line) for line in (root / 'resources/preprocess-schedule.jsonl').read_text().splitlines()]
    assert any('first acquisition calibration' in row.get('limiting_factors', []) for row in events)
    assert sum(row['event'] == 'completed' for row in events) == 5
    assert all(row['acquisitions_per_hour'] > 0 for row in events if row['event'] == 'completed')
    profile = scheduler.read_profile(root, 'preprocess', plan)
    assert profile['elapsed_seconds'] > 0 and max(profile['disk_growth_bytes'].values()) > 0
    assert not scheduler.inspect_leases()


def test_global_cap_across_two_independent_studies_and_failure(runtime):
    root, _ = runtime
    plans = [scheduler.allocate_stage('preprocess', root / name, 2, max_jobs=1)
             for name in ('one', 'two')]
    active = []
    def worker(item):
        active.append(item)
        assert len(active) == 1
        time.sleep(.06)
        active.remove(item)
        return item
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(scheduler.run_jobs, 'preprocess', root / name, [i], plan, worker)
                for i, (name, plan) in enumerate(zip(('one', 'two'), plans))]
        assert [f.result(timeout=3) for f in jobs] == [[0], [1]]
    def broken(item):
        raise RuntimeError('worker failed')
    with pytest.raises(RuntimeError, match='worker failed'):
        scheduler.run_jobs('preprocess', root, [0], plans[0], broken)
    assert not scheduler.inspect_leases()


def test_manual_preprocessing_runs_two_pairs_in_first_wave(runtime):
    root, snap = runtime
    snap['cpu_limits'].update(host=8, docker=8)
    snap['memory_limits'].update(host=20 * GIB, docker=20 * GIB)
    snap.update(host_idle_cpus=0.5, host_available_memory=3 * GIB)
    plan = scheduler.allocate_stage('preprocess', root, 4, jobs=2)
    assert (plan['available_jobs'], plan['concurrent_jobs']) == (2, 2)
    assert (plan['cpus_per_job'], plan['memory_gib_per_job']) == (4, 10)

    wave = threading.Barrier(2, timeout=5)

    def worker(index):
        wave.wait()
        return index

    assert scheduler.run_jobs('preprocess', root, range(4), plan, worker,
                              job_path=lambda i: root / f'case-{i}') == [0, 1, 2, 3]
    events = [json.loads(line) for line in (root / 'resources/preprocess-schedule.jsonl').read_text().splitlines()]
    assert events[0]['available_slots'] == 2
    assert events[-1]['peak_active_jobs'] == 2
    assert not scheduler.inspect_leases()


def test_manual_preprocessing_keeps_quotas_and_disk_checks(runtime):
    root, snap = runtime
    with pytest.raises(ValueError, match='concurrency limit is 1'):
        scheduler.allocate_stage('preprocess', root, 3, jobs=2, max_memory_gib=20,
                                 fixed_resources={'cpus': 2, 'docker_memory': '12g'})
    with pytest.raises(ValueError, match='at least 1 CPU and 8 GiB'):
        scheduler.allocate_stage('preprocess', root, 3, jobs=3, max_memory_gib=20)

    snap['disks']['other-device'] = dict(paths=['/scratch'], total=100 * GIB, free=29 * GIB)
    plan = scheduler.allocate_stage('preprocess', root, 2, jobs=2)
    assert plan['available_jobs'] == 0 and plan['limiting_factors'] == ['disk /scratch']
    with pytest.raises(ValueError, match='Insufficient free disk'):
        scheduler.run_jobs('preprocess', root, [0, 1], plan, lambda _: pytest.fail('worker started'))


def test_pressure_between_admissions(runtime, monkeypatch):
    root, snap = runtime
    plan = scheduler.allocate_stage('postprocess', root, 4, max_jobs=2, fixed_resources={'cpus': 4, 'docker_memory': '8g'})
    held = threading.Event()
    def worker(index):
        if index == 0:
            held.set()
            time.sleep(.11)
            held.clear()
        else:
            assert not held.is_set()
        return index
    def probe_live(*args):
        # This is unrelated non-Docker work. No process can be admitted while it
        # is using the host's remaining memory, even with unused container slots.
        return dict(snap, host_available_memory=(5 if held.is_set() else 80) * GIB)
    monkeypatch.setattr(probe, 'probe', probe_live)
    profile = dict(profile_id=scheduler.profile_id('postprocess', plan), disk_growth_bytes={})
    (root / 'resources').mkdir()
    scheduler.install_profile(root / 'resources', 'postprocess', profile)
    assert scheduler.run_jobs('postprocess', root, range(4), plan, worker) == [0, 1, 2, 3]
    records = [json.loads(line) for line in (root / 'resources/postprocess-schedule.jsonl').read_text().splitlines()]
    assert any(row['event'] == 'admission' and row['available_slots'] == 0 and
               'memory' in row['limiting_factors'] for row in records)


@pytest.mark.parametrize('affinity, expected_cpus', [(16, 6), (4, 4)])
def test_slurm_docker_host_and_affinity_limits(tmp_path, monkeypatch, affinity, expected_cpus):
    from types import SimpleNamespace
    import psutil
    actual_disks = probe.disk_devices(tmp_path, [tmp_path / 'output', tmp_path / 'cache'])
    assert len(actual_disks) == 1 and len(next(iter(actual_disks.values()))['paths']) == 3
    monkeypatch.setattr(probe, 'docker_capacity', lambda: (32, 64 * GIB))
    monkeypatch.setattr(probe, 'require_local_engine', lambda: None)
    monkeypatch.setattr(probe, 'docker_workloads', lambda: [])
    monkeypatch.setattr(probe, '_cgroup_limits', lambda: ([12], [50 * GIB], [40 * GIB]))
    monkeypatch.setattr(psutil, 'cpu_count', lambda **kwargs: 32)
    monkeypatch.setattr(psutil, 'cpu_percent', lambda **kwargs: [0.] * 32)
    monkeypatch.setattr(psutil, 'virtual_memory', lambda: SimpleNamespace(total=64 * GIB, available=48 * GIB))
    monkeypatch.setattr(probe.os, 'sched_getaffinity', lambda pid: set(range(affinity)), raising=False)
    for key in ('SLURM_CPUS_ON_NODE', 'SLURM_JOB_CPUS_PER_NODE', 'SLURM_MEM_PER_NODE'):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv('SLURM_CPUS_PER_TASK', '6')
    monkeypatch.setenv('SLURM_MEM_PER_CPU', '2048')
    snap = probe.probe(tmp_path)
    assert min(snap['cpu_limits'].values()) == expected_cpus
    assert min(snap['memory_limits'].values()) == 2 * expected_cpus * GIB
    assert snap['host_available_memory'] <= 40 * GIB


def test_light_xcpd_pilot_increases_safe_concurrency(runtime, monkeypatch):
    root, _ = runtime
    snap = snapshot(root, cpus=12, gib=24)
    live = set()
    peak = [0]
    def measured(*args):
        jobs = list(live)
        loads = [dict(cpu_used=1.5, memory_used=3 * GIB, cpus=6, memory=9 * GIB,
                      writes=[str(root / f'case-{i}' / 'job')]) for i in jobs]
        return dict(snap, workloads=loads, host_available_memory=(24 - 3 * len(jobs)) * GIB)
    monkeypatch.setattr(probe, 'probe', measured)
    plan = scheduler.allocate_stage('postprocess', root, 4)
    assert (plan['available_jobs'], plan['concurrent_jobs']) == (1, 2)
    assert plan['reserved_memory_bytes_per_job'] == 9 * GIB
    def work(i):
        live.add(i)
        peak[0] = max(peak[0], len(live))
        time.sleep(.12)
        live.remove(i)
        return i
    assert scheduler.run_jobs('postprocess', root, range(4), plan, work,
                              job_path=lambda i: root / f'case-{i}') == [0, 1, 2, 3]
    assert peak[0] == 2
    warm = scheduler.allocate_stage('postprocess', root, 4, fixed_resources=plan)
    assert warm['available_jobs'] == 2
    assert warm['reserved_memory_bytes_per_job'] == warm['memory_gib_per_job'] * GIB == 9 * GIB
    assert warm['reserved_cpus_per_job'] == warm['cpus_per_job'] == 6
    high = dict(peak_cpus=2, peak_memory_bytes=8 * GIB)
    assert scheduler.compute_demand(warm, high, {'cpu': 7, 'memory': 18 * GIB}) == (6, 10 * GIB)


@pytest.mark.parametrize('stage', ['preprocess', 'postprocess'])
def test_full_cpu_allocation_and_explicit_limits(runtime, stage):
    root, snap = runtime
    snap['host_idle_cpus'] = 3.5
    for pairs in (1, 2, 3, 10):
        plan = scheduler.allocate_stage(stage, root, pairs)
        assert plan['cpus_per_job'] * plan['concurrent_jobs'] == 32
    assert scheduler.allocate_stage(stage, root, 1, max_cpus=11)['cpus_per_job'] == 11
    if stage == 'preprocess':
        assert scheduler.allocate_stage(stage, root, 2, jobs=2)['cpus_per_job'] == 16


@pytest.mark.parametrize('pairs, options, expected', [
    (1, {}, (1, 32, 72)),
    (2, {}, (2, 16, 36)),
    (10, {}, (4, 8, 18)),
    (10, {'max_jobs': 2}, (2, 16, 36)),
    (1, {'max_cpus': 8}, (1, 8, 72)),
    (1, {'max_memory_gib': 20}, (1, 32, 20)),
    (2, {'jobs': 2}, (2, 16, 48)),
])
def test_preprocessing_uses_available_budget_without_caps(runtime, pairs, options, expected):
    root, _ = runtime
    plan = scheduler.allocate_stage('preprocess', root, pairs, **options)
    assert (plan['concurrent_jobs'], plan['cpus_per_job'], plan['memory_gib_per_job']) == expected
    limits = probe.tool_resources(plan, 'workflow_memory_mb')
    assert limits['docker_memory'] == f'{expected[2]}g'
    assert limits['cpus'] == expected[1]


@pytest.mark.parametrize('pairs, options, expected', [
    (1, {}, (1, 32, 72)),
    (2, {}, (2, 16, 36)),
    (10, {}, (8, 4, 9)),
    (10, {'max_jobs': 2}, (2, 16, 36)),
    (2, {'max_cpus': 8}, (2, 4, 36)),
    (2, {'max_memory_gib': 32}, (2, 16, 8)),
])
def test_xcpd_uses_available_budget(runtime, pairs, options, expected):
    root, _ = runtime
    plan = scheduler.allocate_stage('postprocess', root, pairs, **options)
    jobs, cpus, gib = expected
    assert plan['concurrent_jobs'] == jobs
    assert probe.tool_resources(plan, 'mem_mb') == {
        'cpus': cpus, 'docker_memory': f'{gib}g', 'mem_mb': gib * 768,
    }


@pytest.mark.parametrize('stage', ['preprocess', 'postprocess'])
def test_imaging_respects_live_limits_and_saved_allocation(runtime, stage):
    root, snap = runtime
    snap['cpu_limits']['docker'] = 12
    snap['memory_limits']['docker'] = 64 * GIB
    snap['host_available_memory'] = 42 * GIB
    snap['workloads'] = [dict(cpu_used=2, memory_used=4 * GIB, cpus=4, memory=8 * GIB, writes=[])]
    plan = scheduler.allocate_stage(stage, root, 2)
    assert (plan['available_cpus'], plan['available_memory_bytes']) == (8, 38 * GIB)
    assert (plan['concurrent_jobs'], plan['cpus_per_job'], plan['memory_gib_per_job']) == (2, 4, 19)
    resumed = scheduler.allocate_stage(stage, root, 1, fixed_resources=plan)
    assert (resumed['cpus_per_job'], resumed['memory_gib_per_job']) == (4, 19)


def test_remote_docker_and_single_cpu(tmp_path, monkeypatch):
    monkeypatch.delenv('DOCKER_CONTEXT', raising=False)
    monkeypatch.setenv('DOCKER_HOST', 'ssh://example')
    with pytest.raises(ValueError, match='remote host'):
        probe.require_local_engine()
    snap = snapshot(tmp_path, cpus=1)
    snap['host_idle_cpus'] = .92
    assert scheduler.available(snap, [], None, None)['cpu'] == 1


def test_jobs_on_other_mounts_can_run_before_full_scratch(runtime, monkeypatch):
    root, snap = runtime
    study_device = next(iter(snap['disks']))
    def devices(folder, scratch=None, cache=None):
        disks = {study_device: snap['disks'][study_device]}
        if root / 'full' in map(Path, scratch or []):
            disks['full'] = dict(paths=['/full-work'], total=100 * GIB, free=25 * GIB)
        if cache:
            disks['cache'] = dict(paths=['/cache'], total=5 * GIB, free=3 * GIB, cache_only=True)
        return disks
    monkeypatch.setattr(probe, 'disk_devices', devices)
    monkeypatch.setattr(probe, 'probe', lambda folder, scratch, cache: dict(snap, disks=devices(folder, scratch, cache)))
    storage = lambda name: [root / name]
    plan = scheduler.allocate_stage('preprocess', root, 2, scratch=[root / 'full', root / 'healthy'], cache='/cache')
    ran = []
    with pytest.raises(ValueError, match='full-work'):
        scheduler.run_jobs('preprocess', root, ['full', 'healthy'], plan, ran.append,
                           job_storage=storage, cache='/cache')
    assert ran == ['healthy']


def test_user_caps_limit_available_share_after_existing_load(runtime):
    _, snap = runtime
    snap['workloads'] = [dict(cpu_used=1, memory_used=3 * GIB, cpus=4, memory=8 * GIB, writes=[])]
    free = scheduler.available(snap, [], 2, 16)
    assert (free['cpu'], free['memory']) == (2, 16 * GIB)
    snap['cpu_limits']['docker'] = 8
    snap['memory_limits']['docker'] = 16 * GIB
    free = scheduler.available(snap, [], 5, 16)
    assert (free['cpu'], free['memory']) == (4, 4 * GIB)


def test_batch_throughput_uses_validated_count_and_parallel_wall_time(runtime, monkeypatch):
    from types import SimpleNamespace

    root, _ = runtime
    clock = [0.]
    monkeypatch.setattr(scheduler, 'time', SimpleNamespace(time=time.time, sleep=time.sleep, monotonic=lambda: clock[0]))
    summaries = []
    for workers in (1, 2):
        folder = root / f'study-{workers}'
        (folder / 'resources').mkdir(parents=True)
        plan = scheduler.allocate_stage('postprocess', folder, 6, max_jobs=workers,
                                        fixed_resources={'cpus': 2, 'docker_memory': '8g'})
        profile = dict(profile_id=scheduler.profile_id('postprocess', plan), peak_cpus=1, peak_memory_bytes=3 * GIB)
        scheduler.install_profile(folder / 'resources', 'postprocess', profile)
        # Six equal-duration acquisitions, in six serial waves or three parallel waves.
        def finish_wave():
            clock[0] += 60
        wave = threading.Barrier(workers, action=finish_wave, timeout=5)
        statuses = ['success', 'skipped_insufficient_time', 'success', 'partial', 'success', 'success']
        def worker(status):
            wave.wait()
            return status
        assert scheduler.run_jobs('postprocess', folder, statuses, plan, worker,
                                  profile_ok=lambda result: result == 'success') == statuses
        log = (folder / 'resources/postprocess-schedule.jsonl').read_text().splitlines()
        event = json.loads(log[-1])
        assert event['event'] == 'batch_completed'
        assert event['submitted_acquisitions'] == event['completed_acquisitions'] == 6
        assert (event['validated_acquisitions'], event['held_acquisitions'], event['other_outcomes']) == (4, 1, 1)
        assert event['planned_concurrency'] == event['peak_active_jobs'] == workers
        summaries.append((event['wall_seconds'], event['validated_acquisitions_per_hour']))
    assert summaries == [(360, 40), (180, 80)]
