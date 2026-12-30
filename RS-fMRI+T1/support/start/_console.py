"""Render Step 3 events in an interactive terminal when Rich is available."""
import sys

from support.pipeline._shared import REPO


def duration(seconds):
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f'{hours:02d}:{minutes:02d}:{seconds:02d}'


def terminal():
    if not sys.stdout.isatty():
        return None
    try:
        from rich.console import Console
        from rich.progress import BarColumn, Progress, TextColumn
        from rich.theme import Theme
    except ImportError:
        return None
    theme = Theme({
        'rule.line': '#67E8F9',
        'heading': 'bold #67E8F9',
        'body': '#CBD5E1',
        'stamp': '#94A3B8',
        'running': '#FBBF24',
        'success': '#4ADE80',
        'failure': '#F87171',
    })
    console = Console(file=sys.stdout, markup=False, highlight=False, emoji=False,
                      style='on #0F172A', theme=theme)
    progress = Progress(
        TextColumn('{task.fields[clock]}', style='stamp', markup=False),
        BarColumn(bar_width=None, style='stamp', complete_style='running', finished_style='success'),
        TextColumn('{task.completed:,.0f}/{task.total:,.0f} {task.description} ({task.fields[percent]}%)',
                   style='body', markup=False),
        TextColumn('{task.fields[elapsed]}', style='stamp', markup=False),
        console=console,
    )
    return Terminal(console, progress)


class Terminal:
    def __init__(self, console, progress):
        self.console = console
        self.progress = progress
        self.task = None
        self.destination = None
        self.participants = None
        self.warnings = 0

    def banner(self, event):
        self.destination = event['destination']
        self.console.rule(characters='━')
        self.console.print(' 🧠 ADNI Pipeline | Step 03\n    BIDS Dataset Preparation', style='heading')
        self.console.rule(characters='━')
        for label, value in [('Repository', REPO), ('Working', event['study']), ('Input', event['original']),
                             ('Output', self.destination), ('Batch', event['batch_id'])]:
            icon = '📦' if label == 'Batch' else '📂'
            self.console.print(f' {icon} {label:<12} {value}', style='body', soft_wrap=True)
        self.console.rule()

    def log(self, clock, message, style='body'):
        self.console.print(f' {clock}   ', style='stamp', end='')
        self.console.print(message, style=style)

    def stop_progress(self):
        if self.task is not None:
            self.progress.stop()
            self.progress.remove_task(self.task)
            self.task = None

    def show_progress(self, event, clock):
        completed, total = event['completed'], event['total']
        copying = event['kind'] == 'copy'
        status = dict(completed=completed, clock=clock, percent=100 * completed // total,
                      elapsed=duration(event['elapsed_seconds']))
        if self.task is None:
            self.console.print(' Preparing BIDS dataset' if copying else ' Checking original images', style='running')
            self.task = self.progress.add_task('sessions' if copying else 'images', total=total, **status)
            self.progress.start()
        else:
            self.progress.update(self.task, **status)
        if completed == total:
            self.stop_progress()
            if copying:
                self.log(clock, f"✓ BIDS NIfTI {event['images']:,}", 'success')
            else:
                self.log(clock, '✓ Original images and sidecars checked', 'success')

    def render(self, event):
        kind = event['kind']
        message = event['message']
        clock = event['time'][11:19]
        if kind in ('check', 'copy'):
            self.show_progress(event, clock)
            return

        self.stop_progress()
        if kind == 'start':
            self.banner(event)
            self.log(clock, '🚀 Starting BIDS preparation (UTC)', 'running')
            self.log(clock, '✓ Study settings checked', 'success')
        elif kind == 'discovery':
            self.participants = event['participants']
            self.log(clock, '✓ Input directory verified', 'success')
            self.log(clock, '✓ EPI–T1w pairs identified', 'success')
            self.console.print(f" 👥 Participants  {self.participants:>8,}\n"
                               f" 🗂️ Sessions      {event['sessions']:>8,}\n"
                               f" 🧲 Acquisitions  {event['epi'] + event['t1']:>8,}  ·  "
                               f"EPI {event['epi']:,}  ·  T1w {event['t1']:,}", style='body')
        elif kind == 'publish':
            self.log(clock, '✓ Session metadata prepared', 'success')
            self.log(clock, 'Publishing BIDS dataset', 'running')
        elif kind == 'verified':
            self.log(clock, '✓ Dataset published', 'success')
            self.log(clock, '✓ Participant mappings verified', 'success')
        elif kind == 'error':
            # The numbered command already reports the diagnostic on stderr.
            self.summary('❌ Failed', event['elapsed_seconds'], 'failure', errors=1)
        elif kind == 'cancelled':
            self.log(clock, message, 'running')
            self.summary('■ Cancelled', event['elapsed_seconds'], 'running')
        elif kind == 'warning':
            self.warnings += 1
            self.log(clock, message, 'running')
        else:
            self.log(clock, message)

    def summary(self, status, elapsed_seconds, style, *, errors=0):
        self.console.rule(characters='━')
        self.console.print(f' {status}', style=style)
        self.console.rule(characters='━')
        if self.participants is not None:
            self.console.print(f' 📊 Participants  {self.participants:>8,}', style='body')
        self.console.print(f' ⚠️ Warnings      {self.warnings:>8,}', style='running' if self.warnings else 'body')
        self.console.print(f' ❌ Errors        {errors:>8,}', style='failure' if errors else 'body')
        self.console.print(f' ⏱️ Elapsed       {duration(elapsed_seconds)}', style='body')
        if style == 'success':
            self.console.print(f' 📦 Saved to      {self.destination}', style='body', soft_wrap=True)
        self.console.rule(characters='━')

    def finish(self, elapsed_seconds):
        self.summary('✅ Success · BIDS preparation completed', elapsed_seconds, 'success')
