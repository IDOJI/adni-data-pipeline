"""Internal supervisor for the Step 3 GUI. It owns the logs and the stop pipe."""
import os
from pathlib import Path
import subprocess
import sys
import time

import psutil

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.gui._project import Project, write_json
from support.gui._runs import active_id, events, read_run, run_folder


def execute(project, folder, record, lock):
    reader, writer = os.pipe()
    try:
        os.set_blocking(reader, False)
        # A stop during worker startup must reach even a one-session conversion.
        stopping = (folder / '.stop').exists()
        if stopping:
            os.write(writer, b'1')
        with (folder / 'events.jsonl').open('ab', buffering=0) as log:
            env = dict(os.environ, ADNI_STEP3_EVENTS_FD=str(log.fileno()),
                       ADNI_STEP3_CANCEL_FD=str(reader), ADNI_STEP3_RUN_ID=record['id'],
                       PYTHONUNBUFFERED='1')
            process = subprocess.Popen(project.command(), pass_fds=(lock, log.fileno(), reader), env=env)
        os.close(reader)
        reader = None
        record.update(status='stopping' if stopping else 'running', pid=process.pid)
        try:
            record['process_start'] = psutil.Process(process.pid).create_time()
        except psutil.Error:
            pass  # A fast validation error may have already exited.
        write_json(folder / 'run.json', record)
        while process.poll() is None:
            if record['status'] == 'running' and (folder / '.stop').exists():
                try:
                    os.write(writer, b'1')
                except BrokenPipeError:
                    pass
                record['status'] = 'stopping'
                write_json(folder / 'run.json', record)
            try:
                process.wait(timeout=0.15)
            except subprocess.TimeoutExpired:
                continue
        last = next(reversed(list(events(folder, limit=65536))), {})
        record['returncode'] = process.returncode
        if process.returncode == 0 and last.get('kind') == 'verified':
            record.update(status='succeeded', message='BIDS dataset and participant mappings verified.')
        elif process.returncode == 130 and last.get('kind') == 'cancelled':
            record.update(status='cancelled', message='Stopped before publication.')
        else:
            if process.returncode == 0:
                message = 'The command exited without a verified completion event. Inspect the participant mappings.'
            elif last.get('kind') == 'error':
                message = last['message']
            else:
                message = f'Step 3 exited with code {process.returncode}. See stderr.log.'
            record.update(status='failed', message=message)
    finally:
        if reader is not None:
            os.close(reader)
        os.close(writer)


def main():
    if len(sys.argv) != 7:
        raise SystemExit('Launch Step 3 from the Pipeline Manager.')
    _, descriptor, run_id, study, output, batch, previous_step = sys.argv
    lock = int(descriptor)
    folder = run_folder(Path(study), run_id)
    if (lock < 3 or not os.path.samestat(os.fstat(lock), (folder.parent / '.manager.lock').stat())
            or active_id(folder.parent) != run_id):
        raise SystemExit('Missing active Step 3 manager lock.')
    record = read_run(Path(study), run_id)
    if record['status'] not in ('starting', 'stopping'):
        raise SystemExit('This run has already started.')
    try:
        project = Project.parse(study, output, batch, previous_step)
        execute(project, folder, record, lock)
    except Exception as exc:
        print(f'Step 3 supervisor: {exc}', file=sys.stderr)
        record.update(status='failed', message=str(exc))
    record['finished'] = time.time()
    write_json(folder / 'run.json', record)
    (folder / '.stop').unlink(missing_ok=True)


if __name__ == '__main__':
    main()
