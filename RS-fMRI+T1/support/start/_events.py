"""Pipeline progress and Step 3 cooperative cancellation over inherited descriptors."""
from datetime import datetime, timezone
import fcntl
import json
import os
import re
import stat
import sys
import time


class Cancelled(SystemExit):
    """Stop staging without adding a conversion error to the workbook."""

    def __init__(self):
        super().__init__(130)


def descriptor(name, *, cancel=False):
    value = os.environ.get(name)
    if value is None:
        return None
    if not value.isascii() or not value.isdecimal() or int(value) < 3:
        raise ValueError(f'Invalid {name}')
    fd = int(value)
    mode = os.fstat(fd).st_mode
    access = fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE
    if cancel:
        if not stat.S_ISFIFO(mode) or access != os.O_RDONLY or os.get_blocking(fd):
            raise ValueError(f'{name} must be a nonblocking pipe reader')
    elif not (stat.S_ISREG(mode) or stat.S_ISFIFO(mode)) or access == os.O_RDONLY:
        raise ValueError(f'{name} must be a writable file or pipe')
    return fd


class ExecutionEvents:
    def __init__(self, *, output=None, cancel=None, console=None):
        self.output = output
        self.cancel = cancel
        self.console = console
        self.started = time.monotonic()
        self.run_id = None
        self.progress = {}

    @classmethod
    def from_environment(cls):
        from ._console import terminal

        events = cls(output=descriptor('ADNI_STEP3_EVENTS_FD'),
                     cancel=descriptor('ADNI_STEP3_CANCEL_FD', cancel=True),
                     console=terminal())
        if events.output is not None:
            events.run_id = os.environ.get('ADNI_STEP3_RUN_ID')
            if events.run_id is not None and not re.fullmatch(r'[0-9a-f]{32}', events.run_id):
                raise ValueError('Invalid ADNI_STEP3_RUN_ID')
        return events

    def checkpoint(self):
        if self.cancel is None:
            return
        try:
            data = os.read(self.cancel, 4096)
        except BlockingIOError:
            return
        if not data or b'1' in data:
            raise Cancelled()

    def emit(self, kind, message, **fields):
        if self.output is None and self.console is None:
            return
        event = dict(time=datetime.now(timezone.utc).isoformat(timespec='milliseconds'),
                     kind=kind, message=message, elapsed_seconds=int(time.monotonic() - self.started))
        if kind == 'start':
            event.update(fields)
        else:
            self.progress.update(fields)
            event.update(self.progress)
        if self.run_id is not None:
            event['run_id'] = self.run_id
        if self.output is not None:
            data = memoryview((json.dumps(event, separators=(',', ':')) + '\n').encode())
            try:
                while data:
                    written = os.write(self.output, data)
                    if not written:
                        raise OSError('Short write to event stream')
                    data = data[written:]
            except OSError as exc:
                # A disconnected observer must not interrupt publication.
                self.output = None
                print(f'Error writing Step 3 events: {exc}', file=sys.stderr)
        if self.console is not None:
            self.console.render(event)

    def finish(self):
        if self.console is not None:
            self.console.finish(int(time.monotonic() - self.started))


def run_imaging(cli, entry, *, step, stage, args=None):
    from ._console import terminal
    from ._study import run

    if args is None:
        args = cli.parse_args()
    args.events = ExecutionEvents(console=terminal(step=step))
    try:
        run(cli, entry, args=args, stage=stage)
    except KeyboardInterrupt:
        args.events.emit('cancelled', f'Step {step} interrupted')
        raise
    except (Exception, SystemExit):
        args.events.emit('error', f'Step {step} failed')
        raise
    if not getattr(args, 'dry_run', False):
        args.events.finish()
