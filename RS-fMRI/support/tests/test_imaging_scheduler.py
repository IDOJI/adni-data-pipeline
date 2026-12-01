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
import imaging_resources as probe
import imaging_scheduler as scheduler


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


def test_engine_stats_and_reserved_resources(monkeypatch):
    def docker(args, **kwargs):
        if args[1] == 'stats':
            stdout = 'abcd 175.0% 2.5GiB / 8GiB\n'
        else:
            stdout = 'abcd 4000000000 8589934592 [{"Source":"/case/visit/work","RW":true}]'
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
    assert (external['cpu'], external['external_containers']) == (4, 1)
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
    assert overlaps[0] == (0, 1) and peak == 3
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


def test_slurm_docker_host_and_affinity_limits(tmp_path, monkeypatch):
    import psutil
    actual_disks = probe.disk_devices(tmp_path, [tmp_path / 'output', tmp_path / 'cache'])
    assert len(actual_disks) == 1 and len(next(iter(actual_disks.values()))['paths']) == 3
    monkeypatch.setattr(probe, 'docker_capacity', lambda: (32, 64 * GIB))
    monkeypatch.setattr(probe, 'docker_workloads', lambda: [])
    monkeypatch.setattr(probe, '_cgroup_limits', lambda: ([12], [50 * GIB], [40 * GIB]))
    monkeypatch.setattr(psutil, 'cpu_count', lambda: 32)
    monkeypatch.setattr(psutil, 'cpu_percent', lambda **kwargs: [0.] * 32)
    monkeypatch.setenv('SLURM_CPUS_PER_TASK', '6')
    monkeypatch.setenv('SLURM_MEM_PER_CPU', '2048')
    snap = probe.probe(tmp_path)
    assert min(snap['cpu_limits'].values()) == 6
    assert min(snap['memory_limits'].values()) == 12 * GIB
    assert snap['host_available_memory'] <= 40 * GIB
