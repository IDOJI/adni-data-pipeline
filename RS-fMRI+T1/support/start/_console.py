"""Optional Rich display for the same events consumed by the Step 3 manager."""
import sys

from support.pipeline._shared import REPO


def terminal():
    if not sys.stdout.isatty():
        return None
    try:
        from rich.console import Console
        from rich.progress import BarColumn, MofNCompleteColumn, Progress, TaskProgressColumn, TextColumn
    except ImportError:
        return None
    console = Console(file=sys.stdout, markup=False, highlight=False)
    progress = Progress(TextColumn('{task.fields[clock]}', markup=False),
                        TextColumn('{task.description}', markup=False),
                        BarColumn(bar_width=None, complete_style='cyan', finished_style='green'),
                        MofNCompleteColumn(), TaskProgressColumn('{task.percentage:>3.0f}%', style='cyan', markup=False),
                        console=console, transient=True)
    return Terminal(console, progress)


class Terminal:
    def __init__(self, console, progress):
        self.console = console
        self.progress = progress
        self.task = None
        self.destination = None

    def stop_progress(self):
        if self.task is not None:
            self.progress.stop()
            self.progress.remove_task(self.task)
            self.task = None

    def render(self, event):
        kind = event['kind']
        message = event['message']
        clock = event['time'][11:19]
        if kind in ('check', 'copy'):
            completed, total = event['completed'], event['total']
            if completed < total:
                if self.task is None:
                    self.task = self.progress.add_task(message, total=total, completed=completed, clock=clock)
                    self.progress.start()
                else:
                    self.progress.update(self.task, completed=completed, clock=clock)
                return
            self.stop_progress()
            if kind == 'check':
                self.console.print(f'{clock}  Checked  {completed}/{total} original images', style='cyan')
            else:
                self.console.print(f"{clock}  Copied   {completed}/{total} sessions (100%)  ·  "
                                   f"BIDS NIfTI {event['images']}", style='green')
            return

        self.stop_progress()
        if kind == 'start':
            self.destination = event['destination']
            self.console.rule('ADNI · Step 03 · Build BIDS', style='bold cyan')
            for label, value in [('Repo', REPO), ('Study', event['study']), ('Input', event['original']),
                                 ('Output', self.destination), ('Batch', event['batch_id'])]:
                self.console.print(f'{label:<7} {value}', soft_wrap=True)
            self.console.print(f'{clock}  Start    {message} (UTC)', style='cyan')
        elif kind == 'discovery':
            self.console.print(f"{clock}  Found    Participants {event['participants']}  ·  "
                               f"Sessions {event['sessions']}\n"
                               f"                   Original EPI {event['epi']}  ·  Original T1 {event['t1']}",
                               style='cyan')
        elif kind == 'verified':
            self.console.print(f'{clock}  Verified BIDS root and participant mappings', style='green')
        elif kind == 'error':
            # The numbered command already reports the diagnostic on stderr.
            self.summary('Failed', event['elapsed_seconds'], 'bold dark_orange')
        elif kind == 'cancelled':
            self.console.print(f'{clock}  {message}', style='dark_orange')
            self.summary('Cancelled', event['elapsed_seconds'], 'bold dark_orange')
        else:
            self.console.print(f'{clock}  {message}', style='dark_orange' if kind == 'warning' else 'cyan')

    def summary(self, status, elapsed_seconds, style):
        minutes, seconds = divmod(elapsed_seconds, 60)
        hours, minutes = divmod(minutes, 60)
        self.console.rule(f'{status} · {hours:02d}:{minutes:02d}:{seconds:02d}', style=style)

    def finish(self, elapsed_seconds):
        self.console.print(f'Saved   {self.destination}', soft_wrap=True)
        self.summary('Success', elapsed_seconds, 'bold green')
