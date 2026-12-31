"""Exercise the optional Step 3 manager through its detached worker."""
import fcntl
import hashlib
from importlib import import_module
import json
from pathlib import Path
import shlex
import sys
import time

import nibabel as nib
import numpy as np
import pytest
from openpyxl import load_workbook

from support.gui import _project, _runs


def make_study(root, *, broken=False):
    study = root / "Study 한글 '$(touch PWNED); [space]"
    original = study / _project.STEP2_DIR / '999_S_9999'
    (original / 'EPI').mkdir(parents=True)
    (original / 'T1').mkdir()
    images = {
        'EPI/999_S_9999_EPI_2020-01-01_I100.nii.gz': (4, 4, 4, 3),
        'EPI/999_S_9999_EPI_2020-01-02_I101.nii.gz': (4, 4, 4, 3),
        'T1/999_S_9999_T1_2020-01-01_I200.nii.gz': (4, 4, 4),
    }
    digests = {}
    for relative, shape in images.items():
        path = original / relative
        nib.save(nib.Nifti1Image(np.zeros(shape, dtype=np.uint8), np.eye(4)), path)
        sidecar = path.with_suffix('').with_suffix('.json')
        sidecar.write_bytes(b'{"Synthetic":true,"Label":"Step 2 original"}\n')
        digests[path] = hashlib.sha256(path.read_bytes()).hexdigest()
        digests[sidecar] = hashlib.sha256(sidecar.read_bytes()).hexdigest()
    if broken:
        (original / 'EPI/999_S_9999_EPI_2020-01-01_I100.json').write_text('{bad json')
    return study, digests


def wait_run(study, run_id):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        state = _runs.read_run(study, run_id)
        if state['status'] not in _runs.ACTIVE:
            return state
        time.sleep(.05)
    pytest.fail(f'Step 3 worker did not finish: {run_id}')


def test_worker_runs_documented_argv_and_preserves_step2(tmp_path):
    study, originals = make_study(tmp_path)
    project = _project.Project.parse(str(study), 'Step03 output ; [safe]', '')
    expected = [sys.executable, str(_project.SCRIPT), str(study), str(study / _project.STEP2_DIR),
                '--bids', str(project.destination)]
    assert project.command() == expected
    assert shlex.split(project.preview()) == expected
    with pytest.raises(ValueError, match='Previous step'):
        _project.Project.parse(str(study), 'Step03', '', '../outside')

    # Hold the study lock at a synchronization point to prove duplicate starts fail.
    runs = _runs.runs_folder(study)
    runs.mkdir(parents=True)
    lock = open(runs / '.manager.lock', 'a+b')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    with pytest.raises(ValueError, match='Another Step 3 run'):
        _runs.start(project)
    fcntl.flock(lock, fcntl.LOCK_UN)
    lock.close()

    run_id = _runs.start(project)
    state = wait_run(study, run_id)
    assert state['status'] == 'succeeded', state
    assert state['command'] == expected
    assert state['id'] == run_id
    assert not _runs.stop(study, run_id)
    assert not (tmp_path / 'PWNED').exists()
    assert len(list(project.destination.rglob('*_bold.nii.gz'))) == 2
    mapping = project.destination / 'sub-999S9999/sub-999S9999_mapping.json'
    sessions = json.loads(mapping.read_text())['Sessions']
    assert [s['T1']['ImageID'] for s in sessions] == ['200', '200']
    assert not (project.destination / 'sourcedata').exists()
    for path, digest in originals.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    with pytest.raises(ValueError, match='already in use'):
        _runs.start(project)


def test_failed_worker_records_run_id_and_history_recovers(tmp_path):
    study, _ = make_study(tmp_path, broken=True)
    project = _project.Project.parse(str(study), 'Step03', '')
    run_id = _runs.start(project)
    state = wait_run(study, run_id)
    assert state['status'] == 'failed'
    workbook = load_workbook(study / 'Step03_❌fail/pipeline_errors.xlsx', read_only=True)
    assert run_id in [row[-1] for row in workbook['Errors'].iter_rows(min_row=2, values_only=True)]

    orphan = 'f' * 32
    folder = _runs.run_folder(study, orphan)
    folder.mkdir()
    (folder / 'run.json').write_text(json.dumps(dict(id=orphan, status='running', started=1,
                                                       study=str(study), batch='', output='Step03')))
    for name in _runs.LOGS:
        (folder / name).touch()
    assert _runs.read_run(study, orphan)['status'] == 'interrupted'
    (folder / 'run.json').write_text('{broken')
    assert all(row['id'] != orphan for row in _runs.history(study))


def test_settings_roundtrip_and_symlink_rejection(tmp_path, monkeypatch):
    study, _ = make_study(tmp_path)
    project = _project.Project.parse(str(study), 'Step03', 'Batch_001')
    settings = tmp_path / 'config' / 'step3.json'
    monkeypatch.setattr(_project, 'SETTINGS', settings)
    _project.save_settings(project)
    assert _project.load_settings() == project.fields()
    (study / _project.STEP2_DIR).rename(study / 'Step02')
    settings.write_text(json.dumps(dict(study=str(study), output='Step03', batch='Batch_001')))
    assert _project.load_settings() == dict(project.fields(), previous_step='Step02')
    target = tmp_path / 'real-settings.json'
    target.write_text(json.dumps(project.fields()))
    settings.unlink()
    settings.symlink_to(target)
    with pytest.raises(ValueError, match='symbolic link'):
        _project.load_settings()
    with pytest.raises(ValueError, match='symbolic link'):
        _project.save_settings(project)


@pytest.mark.parametrize('result', ['cancelled', 'succeeded', 'failed'])
def test_final_record_waits_for_worker_lock(tmp_path, result):
    study, _ = make_study(tmp_path)
    run_id = 'b' * 32
    folder = _runs.run_folder(study, run_id)
    folder.mkdir(parents=True)
    record = dict(id=run_id, status=result, started=1, finished=2, message='Done',
                  study=str(study), batch='', output='Step03')
    with (folder.parent / '.manager.lock').open('wb') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        lock.write(run_id.encode('ascii'))
        lock.flush()
        (folder / 'run.json').write_text(json.dumps(record))
        assert _runs.history(study)[0]['status'] == 'finishing'
        assert not _runs.stop(study, run_id)
        assert not (folder / '.stop').exists()
    assert _runs.read_run(study, run_id) == record


def test_stop_requested_before_command_launch(tmp_path, monkeypatch):
    worker = import_module('support.gui.00_32_run_step3')
    study, _ = make_study(tmp_path)
    run_id = 'a' * 32
    folder = _runs.run_folder(study, run_id)
    folder.mkdir(parents=True)
    (folder / '.stop').touch()
    record = dict(id=run_id, status='stopping')
    popen = worker.subprocess.Popen

    def verify_stop_ready(*args, **kwargs):
        # Verify that the child sees a pending stop even before its first instruction.
        from select import select

        reader = int(kwargs['env']['ADNI_STEP3_CANCEL_FD'])
        assert select([reader], [], [], 0)[0] == [reader]
        return popen(*args, **kwargs)

    monkeypatch.setattr(worker.subprocess, 'Popen', verify_stop_ready)
    with (folder.parent / '.manager.lock').open('a+b') as lock:
        worker.execute(_project.Project(study), folder, record, lock.fileno())
    assert record['status'] == 'cancelled' and record['returncode'] == 130
    assert not (study / _project.STEP3_DIR).exists()
    assert not (study / 'metadata/current.json').exists()


def test_stage_history_and_legacy_history_coexist(tmp_path):
    study, _ = make_study(tmp_path)
    assert _runs.runs_folder(study) == study / 'Step03_BIDS_❌fail/runs'
    ids = ('a' * 32, 'b' * 32)
    for base, run_id in zip((study / 'metadata/runs', _runs.runs_folder(study)), ids):
        folder = base / run_id
        folder.mkdir(parents=True)
        (folder / 'run.json').write_text(json.dumps(dict(id=run_id, status='succeeded', started=1,
                                                        finished=2, message='Done', study=str(study),
                                                        batch='', output='Step03_BIDS')))
    assert {row['id'] for row in _runs.history(study)} == set(ids)
    assert _runs.run_folder(study, ids[0]) == study / 'metadata/runs' / ids[0]
    assert _runs.run_folder(study, ids[1]) == _runs.runs_folder(study) / ids[1]
    assert not (study / 'shared-metadata').exists()
