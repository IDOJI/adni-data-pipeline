"""Manage detached Step 3 runs. The study owns the history, not the browser session."""
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from threading import Thread
import time
from uuid import uuid4

from ._project import LAB, Project, write_json

WORKER = Path(__file__).with_name('00_32_run_step3.py')
ACTIVE = {'starting', 'running', 'stopping', 'finishing'}
FINAL = {'succeeded', 'failed', 'cancelled', 'interrupted'}
LOGS = ('events.jsonl', 'stdout.log', 'stderr.log')


def runs_folder(study):
    root = study / 'Step03_BIDS_❌fail/runs'
    if root.resolve() != root:
        raise ValueError('Study run history must not use symbolic links.')
    return root


def run_folder(study, run_id):
    if not re.fullmatch('[0-9a-f]{32}', run_id):
        raise ValueError('Invalid run ID.')
    path = runs_folder(study) / run_id
    previous = study / 'metadata/runs' / run_id
    if previous.resolve() != previous:
        raise ValueError('Redirected previous run folder.')
    if previous.exists():
        if path.exists():
            raise ValueError('Duplicate run identity in current and previous history.')
        path = previous
    if path.is_symlink():
        raise ValueError('Redirected run folder.')
    return path


def read_file(folder, name, *, limit=None):
    """Read a bounded tail for the monitor, or the entire log for an explicit download."""
    if name not in (*LOGS, 'run.json'):
        raise ValueError('Unknown run file.')
    path = folder / name
    if path.resolve() != path or not path.is_file():
        raise ValueError(f'Invalid run file: {name}')
    with path.open('rb') as stream:
        if limit is not None and os.fstat(stream.fileno()).st_size > limit:
            stream.seek(-limit, os.SEEK_END)
            stream.readline()
        return stream.read()


def events(folder, *, limit=512 * 1024):
    for line in read_file(folder, 'events.jsonl', limit=limit).splitlines():
        try:
            event = json.loads(line)
            if not isinstance(event, dict) or event.get('run_id') != folder.name:
                continue
            datetime.fromisoformat(event['time'])
            if not isinstance(event.get('message'), str) or not isinstance(event.get('kind'), str):
                continue
            if event['kind'] in ('check', 'copy', 'discovery', 'publish', 'verified'):
                if not all(type(event.get(k)) is int and event[k] >= 0 for k in
                           ('participants', 'sessions', 'epi', 't1', 'images', 'completed', 'total')):
                    continue
                if event['completed'] > event['total']:
                    continue
        except (KeyError, TypeError, ValueError, OverflowError):
            continue  # A writer may be partway through the last line.
        yield event


def active_id(root):
    """An inherited file lock survives a UI restart and cannot be confused with a recycled PID."""
    lock = root / '.manager.lock'
    if not lock.exists():
        return None
    with os.fdopen(os.open(lock, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return stream.read(32).decode('ascii')
    return None


def read_run(study, run_id):
    folder = run_folder(study, run_id)
    active = active_id(folder.parent)
    state = json.loads(read_file(folder, 'run.json'))
    if (not isinstance(state, dict) or state.get('id') != run_id or state.get('study') != str(study)
            or not all(isinstance(state.get(k), str) for k in ('status', 'batch', 'output'))):
        raise ValueError('Invalid Step 3 run record.')
    if state['status'] not in ACTIVE | FINAL or not isinstance(state.get('message', ''), str):
        raise ValueError('Invalid run status.')
    try:
        datetime.fromtimestamp(state['started'])
        if 'finished' in state:
            datetime.fromtimestamp(state['finished'])
    except (KeyError, TypeError, ValueError, OverflowError, OSError) as exc:
        raise ValueError('Invalid run timestamp.') from exc
    if state['status'] in ACTIVE:
        if active != run_id:
            state.update(status='interrupted', message='The worker exited without a final record. Check the output before retrying.')
        elif (folder / '.stop').exists():
            state['status'] = 'stopping'
    elif 'finished' not in state or 'message' not in state:
        raise ValueError('Missing final run details.')
    elif active == run_id:
        # The worker writes its final record just before releasing the study lock.
        # Keep the Run button disabled until a new worker can acquire it.
        state['status'] = 'finishing'
    return state


def history(study):
    current = runs_folder(study)
    previous = study / 'metadata/runs'
    if previous.resolve() != previous:
        raise ValueError('Previous run history must not use symbolic links.')
    rows = []
    for root in (current, previous):
      if root.is_dir():
        for path in root.iterdir():
            if path.name.startswith('.'):
                continue
            try:
                rows.append(read_run(study, path.name))
            except (OSError, ValueError):
                continue  # One incomplete or foreign record must not hide other runs.
    return sorted(rows, key=lambda row: row['started'], reverse=True)


def stop(study, run_id):
    """Request a stop for this run only. No signals or commands come from editable history."""
    if read_run(study, run_id)['status'] not in ('starting', 'running'):
        return False
    folder = run_folder(study, run_id)
    try:
        (folder / '.stop').touch(mode=0o600, exist_ok=False)
    except FileExistsError:
        pass
    return True


def start(project):
    project = Project.parse(**project.fields())
    if project.destination.exists() and (
            not project.destination.is_dir() or any(project.destination.iterdir())):
        raise ValueError('This output is already in use. Choose a new or empty folder.')
    root = runs_folder(project.study)
    previous = project.study / 'metadata/runs'
    if previous.resolve() != previous:
        raise ValueError('Previous run history must not use symbolic links.')
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = os.open(root / '.manager.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError('Another Step 3 run is active for this study.') from exc
        if previous.is_dir() and active_id(previous):
            raise ValueError('An earlier Step 3 run is active for this study.')
        run_id = uuid4().hex
        if os.fstat(lock).st_nlink != 1:
            raise ValueError('Use a dedicated manager lock file.')
        os.ftruncate(lock, 0)
        os.write(lock, run_id.encode('ascii'))
        folder = run_folder(project.study, run_id)
        folder.mkdir(mode=0o700)
        for name in LOGS:
            (folder / name).touch(mode=0o600, exist_ok=False)
        record = dict(id=run_id, status='starting', started=time.time(),
                      command=project.command(), **project.fields())
        write_json(folder / 'run.json', record)
        try:
            # The worker keeps its own session and open log files if Streamlit exits.
            with (folder / 'stdout.log').open('ab') as out, (folder / 'stderr.log').open('ab') as err:
                proc = subprocess.Popen(
                    [sys.executable, str(WORKER), str(lock), run_id, str(project.study),
                     project.output, project.batch, project.previous_step],
                    pass_fds=(lock,), start_new_session=True, cwd=LAB, stdin=subprocess.DEVNULL,
                    stdout=out, stderr=err)
        except OSError as exc:
            record.update(status='failed', message=str(exc), finished=time.time())
            write_json(folder / 'run.json', record)
            raise
        Thread(target=proc.wait, daemon=True).start()
        return run_id
    finally:
        os.close(lock)
