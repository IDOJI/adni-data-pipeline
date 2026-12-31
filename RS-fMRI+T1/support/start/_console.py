"""Render pipeline events in an interactive terminal when Rich is available."""
import re
import sys
import time

from support.pipeline._shared import REPO


def duration(seconds):
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f'{hours:02d}:{minutes:02d}:{seconds:02d}'


def terminal(*, step=3):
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
        *([TextColumn('{task.fields[details]}', style='body', markup=False)] if step in ('4B', 5) else []),
        TextColumn('{task.fields[elapsed]}', style='stamp', markup=False),
        console=console,
    )
    return {1: SelectionTerminal, 2: DicomTerminal, 3: BidsTerminal,
            '4A': PreparationTerminal, '4B': PreprocessingTerminal, 5: PostprocessingTerminal,
            6: ArchiveTerminal, 7: ReviewTerminal, 8: ExportTerminal,
            9: HarmonizationTerminal}[step](console, progress)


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
        self.console.print(f' 🧠 ADNI Pipeline | Step {self.step}\n    {self.title}', style='heading')
        self.console.rule(characters='━')
        paths = [('Repository', REPO), ('Working', event['study']), ('Input', event['original'])]
        paths.extend(('Input', path) for path in event.get('additional_inputs', ()))
        if 'tables' in event:
            paths.append(('QC tables', event['tables']))
        if 'selection' in event:
            paths.append(('Selection', event['selection']))
        if 'binding' in event:
            paths.append(('Binding', event['binding']))
        if self.destination is not None:
            paths.append(('Output', self.destination))
        for label, value in paths:
            self.console.print(f' 📂 {label:<12} {value}', style='body', soft_wrap=True)
        if event.get('batch_id'):
            self.console.print(f" 📦 Batch        {event['batch_id']}", style='body', soft_wrap=True)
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
        status = dict(completed=completed, clock=clock, percent=100 * completed // total,
                      details=event.get('details', ''),
                      elapsed=duration(event['elapsed_seconds']))
        if self.task is None:
            title, unit = self.phases[event['kind']]
            self.console.print(f' {title}', style='running')
            self.task = self.progress.add_task(unit, total=total, **status)
            self.progress.start()
        else:
            self.progress.update(self.task, refresh=self.step == '05', **status)
        if completed == total:
            self.stop_progress()
            self.phase_completed(event, clock)

    def render(self, event):
        kind = event['kind']
        clock = event['time'][11:19]
        if kind in self.phases:
            self.show_progress(event, clock)
            return

        self.stop_progress()
        if kind == 'start':
            self.banner(event)
            self.log(clock, f'🚀 Starting {self.operation} (UTC)', 'running')
            self.log(clock, '✓ Study settings checked', 'success')
        elif kind == 'discovery':
            self.participants = event['participants']
            self.log(clock, '✓ Input directory verified', 'success')
            self.discovery(event, clock)
            self.console.print(f' 👥 Participants  {self.participants:>8,}', style='body')
            if 'sessions' in event:
                self.console.print(f" 🗂️ Sessions      {event['sessions']:>8,}", style='body')
            self.console.print(f" 🧲 Acquisitions  {event['epi'] + event['t1']:>8,}  ·  "
                               f"EPI {event['epi']:,}  ·  T1w {event['t1']:,}", style='body')
        elif kind == 'error':
            # The numbered command already reports the diagnostic on stderr.
            self.summary('❌ Failed', event['elapsed_seconds'], 'failure', errors=1)
        elif kind == 'cancelled':
            self.log(clock, event['message'], 'running')
            self.summary('■ Cancelled', event['elapsed_seconds'], 'running')
        elif kind == 'warning':
            self.warnings += event.get('count', 1)
            self.log(clock, event['message'], 'running')
        else:
            self.milestone(event, clock)

    def summary(self, status, elapsed_seconds, style, *, errors=0):
        self.console.rule(characters='━', style='#A78BFA' if self.step in ('4B', '05', '06') else 'rule.line')
        self.console.print(f' {status}', style=style)
        self.console.rule(characters='━', style='#A78BFA' if self.step in ('4B', '05', '06') else 'rule.line')
        if self.participants is not None:
            self.console.print(f' 📊 Participants  {self.participants:>8,}', style='body')
        self.console.print(f' ⚠️ Warnings      {self.warnings:>8,}', style='running' if self.warnings else 'body')
        self.console.print(f' ❌ Errors        {errors:>8,}', style='failure' if errors else 'body')
        self.console.print(f' ⏱️ Elapsed       {duration(elapsed_seconds)}', style='body')
        if style == 'success' and self.destination is not None:
            self.console.print(f' 📦 Saved to      {self.destination}', style='body', soft_wrap=True)
        self.console.rule(characters='━', style='#A78BFA' if self.step in ('4B', '05', '06') else 'rule.line')

    def finish(self, elapsed_seconds):
        self.summary(f'✅ Success · {self.operation} completed', elapsed_seconds, 'success')


class ImagingTerminal(Terminal):
    def milestone(self, event, clock):
        if event['kind'] == 'verified':
            self.participants = event['participants']
            self.log(clock, event['message'], 'success')
            self.result(event)
            self.console.print(f" 📄 Receipt      {event['receipt']}", style='body', soft_wrap=True)
        else:
            self.log(clock, event['message'], 'running' if event['kind'] == 'work' else 'success')

    def result(self, event):
        self.console.print(f" 🗂️ {self.result_label:<12} {event['accepted']:,}  ·  Held {event['held']:,}",
                           style='body')


class PreparationTerminal(ImagingTerminal):
    step = '4A'
    title = 'BIDS Pair Preparation'
    operation = 'Pair preparation'
    result_label = 'Ready pairs'
    phases = {'verify': ('Checking BOLD–T1w pairs', 'EPIs')}

    def phase_completed(self, event, clock):
        self.log(clock, '✓ EPI readiness checks completed', 'success')


class ProcessingTerminal(ImagingTerminal):
    result_label = 'Published'
    published = None

    def milestone(self, event, clock):
        if event['kind'] == 'plan':
            self.log(clock, event['message'], 'running')
            self.summary('Dry run · Resource plan only', event['elapsed_seconds'], 'running')
        elif event['kind'] == 'verified':
            # Show the individual receipt, then count all verified participants in the summary.
            participants = self.participants or 0
            published = self.published or 0
            super().milestone(event, clock)
            self.participants += participants
            self.published = published + event['accepted']
        else:
            super().milestone(event, clock)

    def finish(self, elapsed_seconds):
        if self.published == 0:
            self.summary(self.empty_status, elapsed_seconds, 'running')
        elif self.published:
            super().finish(elapsed_seconds)


class LiveTerminal:
    live = None

    def timed_work(self, event):
        from rich.live import Live
        from rich.text import Text

        started = time.monotonic()

        def current():
            elapsed = duration(int(time.monotonic() - started))
            return Text(f"   › {elapsed}  {event['message']}", style='running')

        self.live = Live(console=self.console, get_renderable=current, refresh_per_second=2)
        self.live.start(refresh=True)

    def begin_display(self, display):
        from rich.live import Live

        self.stop_progress()
        self.sessions = display
        self.live = Live(console=self.console, get_renderable=self.sessions.render, refresh_per_second=2)
        self.live.start(refresh=True)
        return self.sessions

    def stop_progress(self):
        if self.live is not None:
            self.live.stop()
            self.live = None


class LiveProcessingTerminal(LiveTerminal, ProcessingTerminal):
    def banner(self, event):
        self.destination = event['destination']
        self.console.rule(characters='━')
        self.console.print(f' 🧠 ADNI Pipeline | Step {self.step} · {self.title}', style='heading')
        self.console.rule(characters='━')
        self.console.print(f" Participant  {event['participant']}", style='bold #FBBF24')
        for label, path in [('Workspace', event['study']), (event.get('input_label', 'BIDS input'), event['original']),
                            ('Work folder', event['work_folder']), ('Results', self.destination)]:
            self.console.print(f' {label:<12} {path}', style='body')
        self.show_scans(event.get('scans', ()))
        if event.get('binding'):
            self.console.print(f" Input record  {event['binding']}", style='stamp', soft_wrap=True)
        self.console.rule(style='#64748B')

    def show_scans(self, scans):
        for pair in scans:
            self.console.rule(pair['label'], style='#A78BFA', align='left')
            for role in ('BOLD', 'T1w', 'Confounds', 'Run output'):
                if pair.get(role):
                    self.console.print(f" {role:<12} {pair[role]}", style='body')

class PreprocessingTerminal(LiveProcessingTerminal):
    step = '4B'
    title = 'MRIQC and fMRIPrep'
    operation = 'Preprocessing'
    phases = {'process': ('Preprocessing', 'sessions')}
    empty_status = '⚠️ All sessions held by intake'

    def begin_sessions(self, plans, logs):
        return self.begin_display(SessionDisplay(plans, logs))

    def show_progress(self, event, clock):
        self.sessions.counts = (event['completed'], event['published'], event['held'])
        self.live.refresh()


class SessionDisplay:
    """The scheduler and worker threads report transitions. Rich owns the clock."""
    labels = {
        'wait': 'Waiting for resources', 'prepare': 'Preparing inputs', 'intake': 'Checking intake',
        'mriqc': 'MRIQC · image quality assessment', 'mriqc_check': 'MRIQC · checking outputs',
        'fmriprep': 'fMRIPrep · preprocessing', 'fmriprep_check': 'fMRIPrep · checking outputs',
        'verify': 'Verifying results', 'published': 'Published', 'held': 'Held by intake', 'failed': 'Failed',
    }

    unit = 'sessions'
    accepted = 'Published'
    excluded = 'Held'
    terminal = ('published', 'held', 'failed')

    def __init__(self, plans, logs, *, names=None):
        from threading import Lock
        self.lock = Lock()
        self.logs = logs
        self.started = time.monotonic()
        self.counts = (0, 0, 0)
        self.wait_reason = 'Checking capacity'
        self.final_check = None
        self.launched = {}
        self.names = names if names is not None else {p['epi_key']: f"{p['ptid']} · BOLD I{p['epi_image_id']} · T1w I{p['t1_image_id']}"
                      for p in plans}
        self.history = {key: [('wait', self.started)] for key in self.names}

    def transition(self, key, stage):
        with self.lock:
            history = self.history[key]
            if history[-1][0] != stage:
                history.append((stage, time.monotonic()))
                if stage in ('mriqc', 'fmriprep'):
                    self.launched[key, stage] = time.time()

    def waiting(self, reasons):
        self.wait_reason = ', '.join(reasons) or 'Checking capacity'

    def tool_detail(self, key, stage):
        """Read only the tail of the current attempt. Ignore missing or rotated logs."""
        try:
            folder = self.logs[key]
            latest = max(folder.glob(f'*_{stage}_sub-*_ses-*/console.log'),
                         key=lambda path: path.stat().st_mtime, default=None)
            if latest is None or latest.resolve() != latest or not latest.is_file():
                return ''
            stat = latest.stat()
            if stat.st_mtime < self.launched[key, stage] - 1:
                return ''
            with latest.open('rb') as stream:
                stream.seek(max(0, stat.st_size - 4096))
                tail = stream.read(4096).decode(errors='replace')
            line = re.sub(r'\x1b\[[0-9;]*m', '', tail.strip().splitlines()[-1])
            message = ''.join(c for c in line.split('|')[-1] if c.isprintable()).strip()
            stamp = time.strftime('%H:%M:%S', time.gmtime(stat.st_mtime))
            return f'Last log {stamp} UTC · {message[:100]}' if message else ''
        except (OSError, RuntimeError, IndexError):
            return ''

    def render(self):
        from rich.text import Text
        with self.lock:
            rows = [(key, list(history)) for key, history in self.history.items()]
            now = time.monotonic()
        done, published, held = self.counts
        total = len(rows)
        output = Text()
        output.append(f' {done}/{total} {self.unit} ({100 * done // total}%)', style='bold #A78BFA')
        output.append(f'   {self.accepted} {published} · {self.excluded} {held}   Total {duration(int(now - self.started))}', style='body')
        # Keep active sessions above queued and completed ones on narrow terminals.
        order = dict.fromkeys(self.terminal, 2)
        order.update(wait=1, failed=0, partial=0)
        rows.sort(key=lambda item: order.get(item[1][-1][0], 0))
        waiting = sum(history[-1][0] == 'wait' for _, history in rows)
        if waiting:
            output.append(f'\n Waiting for resources · {waiting} · {self.wait_reason}', style='running')
        if self.final_check is not None:
            elapsed = duration(int(now - self.final_check))
            output.append(f'\n   › {elapsed}  Verifying results · participant handoff', style='running')
        for key, history in rows:
            output.append('\n ' + self.names[key], style='bold #C4B5FD')
            for index, (stage, start) in enumerate(history):
                current = index == len(history) - 1
                terminal = stage in self.terminal
                label = self.labels[stage]
                end = now if current else history[index + 1][1]
                elapsed = duration(int(end - start)) if not terminal else ''
                marker = '›' if current else '·'
                style = 'stamp'
                if current:
                    style = ('success' if stage in ('published', 'success') else
                             'failure' if stage in ('failed', 'partial') else 'running')
                output.append(f'\n   {marker} {elapsed}  {label}', style=style)
                if current and stage in ('mriqc', 'fmriprep', 'container'):
                    detail = self.tool_detail(key, stage)
                    if detail:
                        output.append('\n     ' + detail, style='stamp')
        return output


class XcpdDisplay(SessionDisplay):
    unit = 'runs'
    accepted = 'Validated'
    excluded = 'Skipped'
    terminal = ('success', 'skipped_insufficient_time', 'failed', 'partial', 'pending')
    labels = {
        'wait': 'Waiting for resources', 'prepare': 'Preparing XCP-D inputs',
        'launch': 'Starting or reconnecting to Docker', 'container': 'XCP-D · processing',
        'check': 'Checking input hashes', 'validate': 'Validating outputs and QC',
        'manifest': 'Recording derivative checksums', 'cleanup': 'Checking and cleaning work files',
        'success': 'Validated', 'skipped_insufficient_time': 'Skipped · insufficient time',
        'failed': 'Failed', 'partial': 'Incomplete outputs', 'pending': 'Awaiting retry',
    }

    def __init__(self, rows):
        from support.pipeline._xcpd_contract import run_key
        self.run_key = run_key
        self.details = {}
        self.nodes = {}
        super().__init__((), {}, names={run_key(row): self.label(row) for row in rows})

    @staticmethod
    def label(row):
        fields = [row.get('ptid') or row['sub'], row['ses']]
        fields.extend(row[k] for k in ('task', 'run') if row.get(k))
        fields.extend(f'{k}-{row[k]}' for k in ('acq', 'dir', 'echo', 'rec') if row.get(k))
        if row.get('epi_image_id'):
            fields.append(f"BOLD I{row['epi_image_id']}")
        return ' · '.join(map(str, fields))

    def observe(self, row, stage, tail=None):
        key = self.run_key(row)
        if tail is None:
            self.transition(key, stage)
            return
        # Parallel Nipype nodes can overlap. Report the latest observed node
        # event without turning log lines into a percentage or a completion flag.
        lines = re.sub(r'\x1b\[[0-9;]*m', '', tail[-8192:]).strip().splitlines()
        if lines:
            message = ' '.join(''.join(c for c in lines[-1] if c.isprintable()).split())[:140]
            with self.lock:
                if message and self.details.get(key, (None,))[0] != message:
                    self.details[key] = message, time.monotonic()
                    if '[Node]' in message:
                        self.nodes[key] = self.details[key]

    def tool_detail(self, key, stage):
        with self.lock:
            detail = self.details.get(key)
            node = self.nodes.get(key)
        if not detail:
            return 'Waiting for XCP-D log output'
        lines = []
        for label, entry in [('Node update', node), ('Log update', detail if detail != node else None)]:
            if entry:
                message, observed = entry
                lines.append(f'{label} {duration(int(time.monotonic() - observed))} ago · {message}')
        return '\n     '.join(lines)


class PostprocessingTerminal(LiveProcessingTerminal):
    step = '05'
    title = 'XCP-D Denoising and Connectivity'
    operation = 'XCP-D postprocessing'
    phases = {'process': ('Running XCP-D', 'runs')}
    empty_status = '⚠️ All runs skipped · No derivatives published'

    def milestone(self, event, clock):
        if event['kind'] != 'work':
            return super().milestone(event, clock)
        self.timed_work(event)

    def inputs(self, prepared, app):
        self.stop_progress()
        self.show_scans([{'label': XcpdDisplay.label(row), 'BOLD': row.get('source_bold_file'),
                          'Confounds': row.get('source_confounds_file'), 'Run output': app.stage_dir(pair)}
                         for pair, rows in prepared for row in rows])

    def begin_runs(self, rows):
        return self.begin_display(XcpdDisplay(rows))

    def show_progress(self, event, clock):
        self.sessions.counts = (event['completed'], event['validated'], event['skipped'])
        self.live.refresh()

    def result(self, event):
        self.console.print(f" 🗂️ Completed    {event['accepted']:,}  ·  Pre-QC held {event['held']:,}  ·  "
                           f"Insufficient time {event['skipped']:,}", style='body')
        self.console.print(f" 📄 Review       {event['review']}", style='body', soft_wrap=True)
        if event['derivatives']:
            self.console.print(f" 📂 Derivatives  {event['derivatives']}", style='body', soft_wrap=True)


class ArchiveDisplay:
    """One live row per ZIP. File transfers update counters without printing per block."""
    def __init__(self, completed, total):
        self.completed = completed
        self.total = total
        self.started = time.monotonic()
        self.history = ()
        self.detail = None

    def stage(self, label):
        self.detail = None
        self.history += ((label, time.monotonic()),)

    def file(self, action, path, index, count, size):
        self.detail = (action, path, index, count, size, 0, time.monotonic())

    def advance(self, amount):
        action, path, index, count, size, done, since = self.detail
        self.detail = (action, path, index, count, size, done + amount, since)

    def render(self):
        from rich.text import Text
        history, detail = self.history, self.detail
        now = time.monotonic()
        done, total = self.completed, self.total
        text = Text(f' {done}/{total} ZIPs ({100 * done // total}%)', style='bold #A78BFA')
        text.append(f'   ZIP elapsed {duration(int(now - self.started))}', style='body')
        for index, (label, start) in enumerate(history):
            current = index == len(history) - 1
            end = now if current else history[index + 1][1]
            marker = '›' if current else '·'
            text.append(f'\n   {marker} {duration(int(end - start))}  {label}', style='running' if current else 'stamp')
        if detail:
            action, path, index, count, size, done, since = detail
            text.append(f'\n     {duration(int(now - since))}  {action} · {index:,}/{count:,} · {done:,}/{size:,} bytes', style='body')
            text.append(f'\n     {path}', style='stamp')
        return text


class ArchiveTerminal(LiveTerminal, Terminal):
    step = '06'
    title = 'Participant ZIPs and Cohort Merge'
    phases = ('pack', 'verify', 'merge')

    def banner(self, event):
        self.operation = event['operation']
        self.destination = event['destination']
        self.console.rule(characters='━')
        self.console.print(f' 🧠 ADNI Pipeline | Step {self.step} · {self.title}', style='heading')
        self.console.rule(characters='━')
        self.console.print(f" Workspace    {event['study']}", style='body', soft_wrap=True)
        for path in [event['original'], *event.get('additional_inputs', ())]:
            self.console.print(f' Input        {path}', style='body', soft_wrap=True)
        if self.destination:
            self.console.print(f' Results      {self.destination}', style='body', soft_wrap=True)
        self.console.rule(style='#64748B')

    def begin_zip(self, subject, source, completed, total, *, packing=False):
        self.stop_progress()
        label = 'Shared metadata' if subject == 'cohort_metadata' else f'Participant  {subject}'
        self.console.rule(label, style='#A78BFA', align='left')
        self.console.print(f' Input        {source}', style='body', soft_wrap=True)
        if self.destination:
            target = f'{self.destination}/{subject}.zip' if packing else self.destination
            self.console.print(f' Output       {target}', style='body', soft_wrap=True)
        display = ArchiveDisplay(completed, total)
        display.stage('Creating participant ZIP' if packing else 'Checking ZIP manifest and identity')
        return self.begin_display(display)

    def show_progress(self, event, clock):
        self.sessions.completed = event['completed']
        self.stop_progress()

    def milestone(self, event, clock):
        if event['kind'] == 'work':
            return self.timed_work(event)
        if event['kind'] == 'plan':
            self.participants = event['participants']
            for subject, status, pairs in event['inventory']:
                self.console.print(f' {subject}  ·  {status}  ·  {pairs:,} mapped pairs', style='body')
            self.summary('Dry run · Participant inventory only', event['elapsed_seconds'], 'running')
        elif event['kind'] == 'verified':
            self.participants = event['participants']
            self.log(clock, event['message'], 'success')
            self.console.print(f" 🗂️ ZIPs {event['archives']:,}  ·  Mapped pairs {event['pairs']:,}",
                               style='body')
            if event.get('receipt'):
                self.console.print(f" 📄 Record       {event['receipt']}", style='body', soft_wrap=True)
        else:
            self.log(clock, event['message'], 'running' if event['kind'] == 'work' else 'success')


class ReviewTerminal(Terminal):
    step = '07'
    title = 'Cohort Quality Control and Clinical Eligibility'
    phases = {'iqms': ('Reading BOLD and T1w MRIQC measures', 'IQM files'),
              'review': ('Applying imaging QC and review decisions', 'runs'),
              'clinical': ('Matching clinical records to included scans', 'runs'),
              'inclusion': ('Checking eligibility by EPI Image ID', 'runs')}
    operations = {'iqms': 'Cohort MRIQC flags', 'preview': 'Imaging review preview',
                  'finalize': 'Imaging QC finalization', 'clinical': 'Clinical eligibility audit'}

    def banner(self, event):
        self.action = event['action']
        self.operation = self.operations[self.action]
        super().banner(event)

    def phase_completed(self, event, clock):
        self.log(clock, 'Checking cohort records and output files', 'running')

    def milestone(self, event, clock):
        if event['kind'] != 'verified':
            self.log(clock, event['message'], 'running' if event['kind'] == 'work' else 'success')
            return
        self.participants = event['participants']
        self.pending = event.get('pending', 0)
        self.log(clock, event['message'], 'success')
        self.console.print(f" 📊 {event['counts']}", style='body')
        for label, path in event['records']:
            self.console.print(f' 📄 {label:<12} {path}', style='body', soft_wrap=True)

    def finish(self, elapsed_seconds):
        if self.action == 'preview':
            status = 'Review required' if self.pending else 'Preview ready · No pending reviews'
            self.summary(status, elapsed_seconds, 'running' if self.pending else 'success')
        else:
            super().finish(elapsed_seconds)


class ExportTerminal(Terminal):
    step = '08'
    title = 'Eligible Scans and Analysis Results'
    phases = {'inventory': ('Checking scan identities and QC decisions', 'pairs'),
              'tables': ('Exporting analysis tables and FC matrices', 'pairs'),
              'bids': ('Copying BIDS images and sidecars', 'sessions'),
              'verify': ('Rechecking existing exports', 'pairs')}

    def banner(self, event):
        self.operation = f"{event['format'].upper()} export"
        super().banner(event)

    def phase_completed(self, event, clock):
        if event['kind'] == 'inventory':
            self.log(clock, 'Checking the complete run inventory', 'running')
        else:
            self.log(clock, 'Verifying source evidence and output records', 'running')

    def milestone(self, event, clock):
        if event['kind'] == 'verified':
            self.participants = event['participants']
            self.destination = event['output']
            self.log(clock, event['message'], 'success')
            self.console.print(f" 🗂️ Reviewed {event['reviewed']:,}  ·  Eligible {event['eligible']:,}  ·  "
                               f"Not exported {event['reviewed'] - event['eligible']:,} runs", style='body')
            self.console.print(f" 📦 Pairs        {event['pairs']:,}", style='body')
            if event['existing']:
                self.operation = f'{self.operation} verification'
        else:
            self.log(clock, event['message'], 'running' if event['kind'] == 'work' else 'success')


class HarmonizationTerminal(Terminal):
    step = '09'
    title = 'Connectivity Harmonization with ComBat'
    phases = {'scan': ('Checking EPI identities, scanner records and connectivity', 'EPIs'),
              'fit': ('Fitting ComBat and checking results', 'steps')}

    def banner(self, event):
        self.operation = 'Scanner group audit' if event['action'] == 'audit' else 'ComBat fitting'
        super().banner(event)

    def phase_completed(self, event, clock):
        if event['kind'] == 'scan':
            self.log(clock, 'Selecting the earliest eligible acquisition per participant', 'running')
        else:
            self.log(clock, '✓ Model and connectivity files verified', 'success')

    def milestone(self, event, clock):
        if event['kind'] != 'result':
            self.log(clock, event['message'], 'running' if event['kind'] == 'work' else 'success')
            return
        self.participants = event['selected']
        self.status = event['status']
        self.log(clock, event['message'], 'failure' if self.status == 'blocked' else 'success')
        self.console.print(f" 📊 EPI records {event['audited']:,}  ·  Selected {self.participants:,}  ·  "
                           f"Held {event['held']:,}", style='body')
        self.console.print(f" 🧲 Scanner groups {event['groups']:,}  ·  Minimum per group {event['minimum']:,}",
                           style='body')
        for label, path in event['records']:
            self.console.print(f' 📄 {label:<12} {path}', style='body', soft_wrap=True)

    def finish(self, elapsed_seconds):
        if self.status == 'audit_passed':
            self.summary('✅ Success · Audit passed. Review scanner groups before fitting', elapsed_seconds, 'success')
        else:
            super().finish(elapsed_seconds)


class SelectionTerminal(Terminal):
    step = '01'
    title = 'EPI and T1w Scan Selection'
    operation = 'Scan selection'
    phases = {'pair': ('Matching EPI scans to T1w references', 'EPIs')}

    def phase_completed(self, event, clock):
        self.log(clock, '✓ EPI–T1w matching completed', 'success')

    def milestone(self, event, clock):
        if event['kind'] == 'verified':
            self.participants = event['participants']
            self.log(clock, '✓ Selection records and download list verified', 'success')
            self.console.print(f" 🗂️ Selected pairs  {event['pairs']:,}  ·  Held {event['held']:,}", style='body')
            self.console.print(f" 🧲 Download IDs    {event['epi'] + event['t1']:,}  ·  "
                               f"EPI {event['epi']:,}  ·  T1w {event['t1']:,}", style='body')
            self.console.print(f" 📄 Download list   {event['download']}", style='body', soft_wrap=True)
            self.console.print(f" 📄 Session mapping {event['mapping']}", style='body', soft_wrap=True)
        else:
            self.log(clock, event['message'], 'success')


class BidsTerminal(Terminal):
    step = '03'
    title = 'BIDS Dataset Preparation'
    operation = 'BIDS preparation'
    phases = {'check': ('Checking original images', 'images'), 'copy': ('Preparing BIDS dataset', 'sessions')}

    def discovery(self, event, clock):
        self.log(clock, '✓ EPI–T1w pairs identified', 'success')

    def phase_completed(self, event, clock):
        if event['kind'] == 'copy':
            self.log(clock, f"✓ BIDS NIfTI {event['images']:,}", 'success')
        else:
            self.log(clock, '✓ Original images and sidecars checked', 'success')

    def milestone(self, event, clock):
        if event['kind'] == 'publish':
            self.log(clock, '✓ Session metadata prepared', 'success')
            self.log(clock, 'Publishing BIDS dataset', 'running')
        elif event['kind'] == 'verified':
            self.log(clock, '✓ Dataset published', 'success')
            self.log(clock, '✓ Participant mappings verified', 'success')
        else:
            self.log(clock, event['message'])


class DicomTerminal(Terminal):
    step = '02'
    title = 'DICOM to NIfTI Conversion'
    operation = 'DICOM conversion'
    phases = {'convert': ('Converting DICOM series', 'Image IDs')}

    def discovery(self, event, clock):
        self.log(clock, '✓ Step 1 selection verified', 'success')
        self.log(clock, f"✓ dcm2niix {event['version']}", 'success')

    def phase_completed(self, event, clock):
        converted, total = event['converted'], event['total']
        self.log(clock, f'Converted {converted:,}/{total:,} Image IDs', 'success' if converted == total else 'running')

    def milestone(self, event, clock):
        if event['kind'] == 'publish':
            self.log(clock, 'Publishing NIfTI images and JSON sidecars', 'running')
        elif event['kind'] == 'audit':
            self.console.print(f" 📄 Audit        {event['audit']}", style='body', soft_wrap=True)
        elif event['kind'] == 'verified':
            self.log(clock, '✓ Conversion audit verified', 'success')
        else:
            self.log(clock, event['message'])
