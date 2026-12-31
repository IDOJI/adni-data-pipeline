"""Run XCP-D using the completed preprocessing inventory and publish its outputs."""
from collections import Counter, defaultdict, deque
from contextlib import ExitStack
from dataclasses import dataclass, field
import fcntl
from importlib import import_module
from itertools import zip_longest
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from threading import Lock
from typing import Callable
import yaml

from support.pipeline._shared import read, sha
from support.pipeline._preprocessed_pairs import verified_handoff
from support.start import _subject_outputs
from support.start._step_paths import derivative_root, processing_path, processing_study, public_output, postprocessing_pair, work_area
from support.start._derivatives import publish as publish_derivatives
from support.start._study import LAB, PIPELINE, existing, settings, template
from support.start._imaging import ensure_docker_ready, limits, preview, writable_paths
from support.workflow import _imaging_resources as imaging_resources
from support.workflow._imaging_scheduler import allocate_stage, frozen_limits, run_jobs


def planned_xcpd_work(app, row):
    attempt, record = app.latest(row)
    resuming = bool(record and record['status'] in ('prepared', 'running'))
    if not resuming:
        attempt, _ = app.plan_attempt(row)
    attempt_work = import_module('🔴05-postprocessing-XCP-D.code.internal.xcpd_integrated_qc._04_02_run_xcpd').attempt_work
    return attempt, attempt_work(app.cfg, row, attempt), resuming


def postprocess_storage(app, row):
    attempt, work, _ = planned_xcpd_work(app, row)
    publish = [derivative_root(app.root) / 'xcp_d'] if app.cfg.get('fmriprep_root') else []
    return writable_paths([*publish, app.attempt_root(row), attempt, work, attempt / 'derivatives'])


def run_xcpd_case(app, row, errors):
    ident = dict(subject=row.get('ptid', row.get('sub', '')), epi=row.get('epi_image_id', ''),
                 t1=row.get('mt1_image_id', ''), session=row.get('ses', ''))
    try:
        status = app.run_one(row)
    except Exception as exc:
        errors.add(f'XCP-D worker failed: {exc}', evidence=app.attempt_root(row), **ident)
        raise
    attempt, record = app.latest(row)
    outcome = record['status'] if record else status
    if outcome in ('failed', 'partial', 'skipped_insufficient_time'):
        attempt = attempt or app.attempt_root(row)
        report = attempt / 'output_validation.json'
        validation = json.loads(report.read_text()) if report.is_file() else {}
        message = validation.get('xcpd_errors') or (record or {}).get('error') or outcome
        errors.add(message, status='Skipped' if outcome == 'skipped_insufficient_time' else 'Error',
                   evidence=report if validation else attempt / 'execution.json', **ident)
    return status


def cleanup_xcpd_work(app, pair, completed, verified):
    """Remove only this session's newly successful XCP-D work mounts."""
    xcpd = import_module('🔴05-postprocessing-XCP-D.code.optional.xcpd_integrated_qc.04_01_seeded_xcpd')
    meta = xcpd.load(pair / 'pair_metadata.json')
    ready = xcpd.load(app.stage_dir(pair) / 'archive_ready.json')
    if any((app.stage_dir(pair).parents[1] / relative).is_symlink() for relative in ready['evidence']):
        raise ValueError(f'Redirected XCP-D evidence: {pair}')
    results = {xcpd.key(row): row for row in verified}
    targets = []
    for row, planned_attempt, planned_work in completed:
        if (row['sub'] != 'sub-' + meta['subject'] or row['ses'] != 'ses-' + meta['execution_session_label']
                or Path(row['source_pair']) != pair):
            raise ValueError(f'XCP-D session differs from the verified pair: {pair}')
        result = results.get(xcpd.key(row))
        if not result or result.get('xcpd_status') != 'success' or result.get('functional_outputs_valid') is not True:
            raise ValueError('Missing validated XCP-D result')
        attempt = Path(result['xcpd_attempt'])
        key = xcpd.run_key(row)
        if (not all(re.fullmatch(r'[A-Za-z0-9_-]+', part) for part in (app.config_id, row['sub'], row['ses'], key))
                or attempt != planned_attempt or not re.fullmatch(r'attempt-\d+', attempt.name)
                or attempt.parent != app.attempt_root(row)
                or attempt.resolve() != app.stage_dir(pair).resolve() / 'runs' / key / attempt.name):
            raise ValueError(f'Unexpected XCP-D attempt: {attempt}')
        record = xcpd.load(attempt / 'execution.json')
        if record.get('status') != 'success' or record.get('row') != xcpd.clean(row):
            raise ValueError(f'XCP-D execution differs from the scheduled run: {attempt}')
        work = xcpd.attempt_work(app.cfg, row, attempt)
        expected = attempt.resolve() / 'work'
        mounts = [f'{attempt.resolve()}:/job']
        if app.cfg.get('work_root'):
            if Path(app.cfg['work_root']) != work_area(app.root) / 'xcp_d':
                raise ValueError('Unexpected XCP-D work root')
            expected = work
            mounts.append(f'{work}:/job/work')
        if work != planned_work or work.resolve() != expected or not work.is_dir() or work.is_mount():
            raise ValueError(f'Missing or redirected XCP-D work directory: {work}')
        command = record.get('command', [])
        if not isinstance(command, list) or not all(isinstance(arg, str) for arg in command):
            raise ValueError(f'Invalid XCP-D command: {attempt}')
        options = list(zip(command, command[1:]))
        recorded = [v for flag, v in options if flag == '-v' and v.endswith((':/job', ':/job/work'))]
        if recorded != mounts or ('--work-dir', '/job/work') not in options:
            raise ValueError(f'XCP-D work differs from the recorded mount: {work}')
        targets.append(expected)

    # Check every run before deleting any work. The shared study worker lock is still held.
    for result in verified:
        if result.get('xcpd_status') == 'success':
            root = Path(result['xcpd_attempt']) / 'derivatives'
            if root.is_symlink():
                raise ValueError(f'Redirected XCP-D derivatives: {root}')
            for link in root.rglob('*'):
                if link.is_symlink() and any(link.resolve().is_relative_to(work) for work in targets):
                    raise ValueError(f'XCP-D derivative depends on work: {link}')
    for work in targets:
        shutil.rmtree(work)
        if not getattr(app, 'quiet', False):
            print(f'Removed XCP-D work: {work}', flush=True)


def xcpd_cleanup_worker(app, prepared, pending, worker):
    """Finish each session once, even when its runs complete on different threads."""
    sessions = dict(prepared)
    remaining = Counter(Path(row['source_pair']) for row in pending)
    completed = defaultdict(list)
    lock = Lock()

    def run(row):
        # The container can reuse an existing work tree even for a new attempt.
        attempt, work, resuming = planned_xcpd_work(app, row)
        fresh = not resuming and not any(path.exists() or path.is_symlink() for path in (attempt, work))
        status = worker(row)
        if status not in ('success', 'skipped_insufficient_time'):
            return status
        pair = Path(row['source_pair'])
        with lock:
            if status == 'success' and fresh:
                completed[pair].append((row, attempt, work))
            remaining[pair] -= 1
            if remaining[pair] or pair not in completed:
                return status
            successes = completed.pop(pair)
        if app.mark_ready(pair, sessions[pair]):
            verified = verified_xcpd_rows(app, pair)
            if getattr(app, 'observe', None):
                app.observe(row, 'cleanup')
            try:
                cleanup_xcpd_work(app, pair, successes, verified)
            except (OSError, ValueError, RuntimeError) as exc:
                print(f'Warning: XCP-D work cleanup incomplete for {pair.name}: {exc}', file=sys.stderr, flush=True)
        return status

    return run


@dataclass
class PendingPostprocessing:
    folder: Path
    expected: list
    cfg: dict
    fixed: dict | None
    pair_count: int
    mounts: list
    cache: list
    pending: deque = field(default_factory=deque)
    app: object = field(init=False)
    prepared: list = field(init=False)
    worker: Callable = field(init=False)

    @property
    def config(self):
        return self.folder / 'xcpd.json'

    @property
    def pilot(self):
        return self.app.hub / 'pilot_success.json'


def xcpd_command(config, action, quiet):
    script = LAB / '🔴05-postprocessing-XCP-D/code/optional/xcpd_integrated_qc/04_01_seeded_xcpd.py'
    subprocess.run([sys.executable, script, '--config', config, action], check=True,
                   stdout=subprocess.DEVNULL if quiet else None)


def postprocess(args, folder):
    postprocess_batch(args, [(folder, processing_path(args.study, 'Step04B'))])


def prepare_participant(args, folder, inputs, xcpd, *, multiple):
    dry_run = getattr(args, 'dry_run', False)
    events = getattr(args, 'events', None)
    rich = events is not None and events.console is not None
    scoped = inputs.parent.name == '.execution'

    def banner(participant):
        destination = folder.parents[1] if folder.parent.name == '.execution' else public_output(folder)
        events.emit('start', 'Postprocess fMRIPrep outputs', study=str(args.study),
                    participant=participant, input_label='Step 4B', work_folder=str(folder),
                    original=str(inputs.parents[1] if scoped else public_output(inputs)),
                    destination=str(destination.parent if multiple else destination),
                    binding=str(inputs / 'preprocessed-pairs.json'))

    if rich and scoped:
        banner(inputs.parents[1].name)
        events.emit('work', 'Verifying Step 4B inputs')
    handoff = verified_handoff(inputs)
    expected = list(map(Path, handoff['pairs']))
    if rich and not scoped:
        banner(', '.join(sorted({pair.parent.name for pair in expected})) or 'No published pairs')
    if not expected:
        raise ValueError('All bound acquisitions were held by intake. No published fMRIPrep inputs for XCP-D.')
    if rich:
        events.emit('check', f'✓ Step 4B receipt verified · {len(expected):,} pairs')
        if handoff.get('fmriprep_root'):
            events.emit('check', f"✓ fMRIPrep dataset · {handoff['fmriprep_root']}")
    prep = yaml.safe_load((inputs / 'preprocessing.yaml').read_text())
    config = folder / 'xcpd.json'
    stored = json.loads(config.read_text()) if config.exists() else None
    cfg = template('xcpd_linc.seeded.example.json')
    cfg['random_seed'] = stored['random_seed'] if stored else prep.get('random_seed', cfg['random_seed'])
    cache = args.templateflow or (stored or {}).get('templateflow') or args.study / 'templateflow'
    tf, = writable_paths([Path(cache).expanduser()])
    license_file = Path(args.license or prep['freesurfer_license']).expanduser().resolve()
    cfg.update(root=str(folder), license=str(license_file), templateflow=str(tf), verified_case_archives=True)
    if inputs != folder:
        cfg['preprocessing_root'] = str(inputs)
    if handoff.get('fmriprep_root'):
        cfg.update(fmriprep_root=handoff['fmriprep_root'], work_root=str(work_area(folder) / 'xcp_d'))
    if stored is not None:
        cfg['resources'] = stored['resources']
        if cfg != stored:
            raise ValueError('XCP-D settings differ from the existing study.')
    completed = folder / 'processed-pairs.json'
    if completed.exists():
        if not stored:
            raise ValueError('Completed XCP-D receipt lacks its configuration.')
        app = xcpd.Pipeline.completed_study(config)
        app.quiet = rich
        if rich:
            events.emit('work', 'Checking saved XCP-D results')
        if dry_run:
            verify_processed(completed, expected, app, persist=False)
            if rich:
                events.emit('plan', 'Existing cohort verified · No runs pending')
            else:
                print('Dry run: existing cohort verified. No runs pending.')
        else:
            report_processed(completed, expected, app, events)
        return
    existing(license_file)
    if tf.exists() and not tf.is_dir():
        raise ValueError(f'XCP-D TemplateFlow path must be a directory: {tf}')
    cache_mounts = writable_paths([tf, folder / 'postprocessing/cache'])
    remaining = list(expected)
    mounts = [postprocessing_pair(folder, pair) / 's10' for pair in remaining]
    if stored:
        config_id = cfg['run_id'] + '-' + xcpd.digest(xcpd.run_configuration(cfg, PIPELINE.resolve()))[:12]
        for snapshot in (folder / 'postprocessing').glob('*/configuration.json'):
            prior = json.loads(snapshot.read_text())
            prior_id = prior.pop('_config_id')
            if (prior == xcpd.run_configuration(cfg, prior['repo']) and prior_id != config_id
                    and prior_id == prior['run_id'] + '-' + xcpd.digest(prior)[:12]):
                raise ValueError('Unfinished XCP-D work belongs to a different checkout. '
                                 f'Resume it using the original checkout recorded in {snapshot}.')
        stage_dirs = [postprocessing_pair(folder, pair) / 's10' / config_id for pair in expected]
        remaining = [sd for sd in stage_dirs if not (sd / 'archive_ready.json').is_file()]
        mounts = [sd / 'runs' for sd in remaining]
        for sd in remaining:
            for attempt in sd.glob('runs/*/attempt-*'):
                record = attempt / 'execution.json'
                if record.is_file() and json.loads(record.read_text())['status'] in ('prepared', 'running'):
                    mounts.extend([attempt, attempt / 'work', attempt / 'derivatives'])
    if not remaining:
        if dry_run:
            if rich:
                events.emit('plan', 'No runs pending · Cohort receipt ready for collection')
            else:
                print('No XCP-D acquisitions are pending. The cohort receipt can be collected.')
            return
        app = xcpd.Pipeline(config)
        app.quiet = rich
        with (app.hub / 'worker.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if rich:
                events.emit('work', 'Collecting completed XCP-D runs')
            xcpd_command(config, 'collect', rich)
            report_processed(completed, expected, app, events)
        return
    return PendingPostprocessing(folder, expected, cfg, stored and stored['resources'], len(remaining),
                                 writable_paths(mounts), cache_mounts)


def postprocess_batch(args, participants):
    xcpd = import_module('🔴05-postprocessing-XCP-D.code.optional.xcpd_integrated_qc.04_01_seeded_xcpd')
    groups = {}
    for folder, inputs in participants:
        if inputs.parent.name == '.execution':
            args.error_subject = inputs.parents[1].name
        run = prepare_participant(args, folder, inputs, xcpd, multiple=len(participants) > 1)
        if run is not None:
            quota = frozen_limits(run.fixed) if run.fixed else None
            groups.setdefault(quota, []).append(run)
    args.error_subject = ''
    if not groups:
        return
    events = getattr(args, 'events', None)
    rich = events is not None and events.console is not None
    if not getattr(args, 'dry_run', False):
        if rich:
            events.emit('work', 'Checking Docker and XCP-D resources')
        ensure_docker_ready()
    for runs in groups.values():
        run_queue(args, runs, xcpd)


def run_queue(args, runs, xcpd):
    events = getattr(args, 'events', None)
    rich = events is not None and events.console is not None
    folder = runs[0].folder
    count = sum(run.pair_count for run in runs)
    mounts = [path for run in runs for path in run.mounts]
    cache_mounts = list(dict.fromkeys(path for run in runs for path in run.cache))
    allocation = allocate_stage('postprocess', folder, count, fixed_resources=runs[0].fixed,
                                scratch=mounts, cache=cache_mounts, **limits(args))
    if getattr(args, 'dry_run', False):
        if rich:
            events.emit('plan', f"Pending pairs {count:,} · Jobs {allocation['concurrent_jobs']} · "
                        f"Available now {allocation.get('available_jobs', 1)} · "
                        f"{allocation['cpus_per_job']} CPUs and {allocation['memory_gib_per_job']} GiB per job")
        else:
            preview('postprocess', allocation)
        return
    with ExitStack() as locks:
        for run in runs:
            args.error_subject = run.folder.parents[1].name if run.folder.parent.name == '.execution' else ''
            prepare_runs(args, run, allocation, xcpd, locks)
        args.error_subject = ''
        schedule_runs(args, runs, allocation, cache_mounts)
        for run in runs:
            args.error_subject = run.folder.parents[1].name if run.folder.parent.name == '.execution' else ''
            if rich:
                events.emit('work', 'Verifying XCP-D session outputs and QC')
            for pair, rows in run.prepared:
                if not (run.app.stage_dir(pair) / 'archive_ready.json').exists() and not run.app.mark_ready(pair, rows):
                    raise ValueError(f'XCP-D or QC is incomplete: {pair}. See {run.app.hub / "events.jsonl"}')
            if rich:
                events.emit('work', 'Collecting XCP-D reports and QC tables')
            xcpd_command(run.config, 'collect', rich)
            report_processed(run.folder / 'processed-pairs.json', run.expected, run.app, events)
        args.error_subject = ''


def prepare_runs(args, run, allocation, xcpd, locks):
    events = getattr(args, 'events', None)
    rich = events is not None and events.console is not None
    cfg = run.cfg
    Path(cfg['templateflow']).mkdir(mode=0o700, parents=True, exist_ok=True)
    if not run.fixed:
        cfg['resources'].update(imaging_resources.tool_resources(allocation, 'mem_mb'))
    settings(run.config, cfg)
    app = run.app = xcpd.Pipeline(run.config)
    app.quiet = rich
    if app.pairs() != run.expected:
        raise ValueError('XCP-D inputs differ from the completed preprocessing cohort.')
    lock = locks.enter_context((app.hub / 'worker.lock').open('a'))
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    if rich:
        events.emit('work', 'Checking runs against pre-XCP-D quality criteria')
    prepared = run.prepared = [(pair, app.prepare(pair)) for pair in run.expected]
    if rich:
        events.console.inputs(prepared, app)
        events.emit('work', 'Checking pre-QC decisions and previous attempts')
    app.aggregate()
    app.scheduled_batch = True
    pending = run.pending
    errors = getattr(args, 'errors', None)
    for pair, rows in prepared:
        if (app.stage_dir(pair) / 'archive_ready.json').exists():
            continue
        for row in rows:
            if not row['candidate']:
                if errors is not None:
                    errors.add(row['pre_xcpd_reason'], status='Held', subject=row['ptid'],
                               epi=row['epi_image_id'], t1=row['mt1_image_id'], session=row['ses'],
                               evidence=app.stage_dir(pair) / 'pre_qc.json')
                continue
            attempt, record = app.latest(row)
            status = record['status'] if record else None
            if status == 'success':
                app.verify_final_output_files(dict(row, xcpd_attempt=str(attempt), xcpd_status='success'))
                app.run_one(row)  # Recover the pilot receipt from the validated cached attempt.
            elif status != 'skipped_insufficient_time':
                pending.append(row)
    if pending:
        if rich:
            events.emit('work', 'Checking XCP-D image and command options')
        xcpd_command(run.config, 'preflight', rich)
        if rich:
            events.emit('check', f"✓ XCP-D {cfg['xcpd_version']} verified · {len(pending):,} runs pending")

    run.worker = app.run_one if errors is None else lambda row: run_xcpd_case(app, row, errors)
    if getattr(args, 'cleanup_xcpd_work', False):
        run.worker = xcpd_cleanup_worker(app, prepared, pending, run.worker)


def schedule_runs(args, runs, allocation, cache_mounts):
    events = getattr(args, 'events', None)
    rich = events is not None and events.console is not None
    total = sum(len(run.pending) for run in runs)
    if not total:
        return
    previous = Counter()
    display = None
    if rich:
        display = events.console.begin_runs([row for run in runs for row in run.pending])
        for run in runs:
            run.app.observe = display.observe

    def worker(job):
        run, row = job
        if display:
            display.observe(row, 'prepare')
        try:
            status = run.worker(row)
        except BaseException:
            if display:
                display.observe(row, 'failed')
            raise
        if display:
            display.observe(row, status if status in display.terminal else 'pending')
        return status

    def progress(done, _, validated, skipped, active):
        events.emit('process', 'Processing runs', completed=sum(previous.values()) + done, total=total,
                    validated=previous['success'] + validated,
                    skipped=previous['skipped_insufficient_time'] + skipped, active=active)

    def execute(jobs):
        results = run_jobs('postprocess', runs[0].folder, jobs, allocation, worker,
                           job_path=lambda job: job[0].app.attempt_root(job[1]),
                           job_storage=lambda job: postprocess_storage(job[0].app, job[1]),
                           cache=cache_mounts, progress=progress if rich else None,
                           on_wait=display.waiting if display else None,
                           profile_ok=lambda result: result == 'success', **limits(args))
        previous.update(results)
        for run, row in jobs:
            if not run.pilot.exists():
                _, record = run.app.latest(row)
                if not record or record['status'] != 'skipped_insufficient_time':
                    raise ValueError(f'XCP-D pilot awaits validation. See {run.app.hub / "events.jsonl"}')

    try:
        # The first validated run calibrates the shared queue. A duration skip
        # leaves the pilot gate closed and the next participant gets a turn.
        waiting = deque(run for run in runs if run.pending)
        while waiting and not any(run.pilot.exists() for run in runs):
            run = waiting.popleft()
            execute([(run, run.pending.popleft())])
            if run.pending:
                waiting.append(run)
        while waiting:
            # A participant without a pilot can start only one run. This keeps
            # concurrent workers from racing to write the same pilot receipt.
            eligible = [run.pending if run.pilot.exists() else [run.pending[0]] for run in waiting]
            jobs = [(run, row) for wave in zip_longest(*eligible)
                    for run, row in zip(waiting, wave) if row is not None]
            for run, _ in jobs:
                run.pending.popleft()
            execute(jobs)
            waiting = [run for run in waiting if run.pending]
    finally:
        if display:
            for run in runs:
                run.app.observe = None
            events.console.stop_progress()


def verified_xcpd_rows(app, pair):
    xcpd = import_module('🔴05-postprocessing-XCP-D.code.optional.xcpd_integrated_qc.04_01_seeded_xcpd')

    ready = json.loads(existing(app.stage_dir(pair) / 'archive_ready.json').read_text())
    if (ready.get('status') != 'postprocessing_complete_final_QC_pending'
            or ready.get('config_id') != app.config_id or not ready.get('runs') or not ready.get('evidence')
            or ready.get('subject') != json.loads((pair / 'pair_metadata.json').read_text())['subject']):
        raise ValueError(f'XCP-D or QC is incomplete: {pair}')
    for relative, expected in ready['evidence'].items():
        if Path(relative).is_absolute() or '..' in Path(relative).parts or sha(app.stage_dir(pair).parents[1] / relative) != expected:
            raise ValueError(f'XCP-D completion evidence changed: {app.stage_dir(pair).parents[1] / relative}')
    pre_qc = json.loads(existing(app.stage_dir(pair) / 'pre_qc.json').read_text())
    rows = app.merge(pre_qc['rows'])
    keys = (*xcpd.KEYS, 'pre_xcpd_qc_status', 'xcpd_status', 'xcpd_attempt', 'functional_outputs_valid')
    if (pre_qc.get('config_id') != app.config_id
            or ready['runs'] != [{k: row.get(k) for k in keys} for row in rows]):
        raise ValueError(f'XCP-D run evidence differs from the completion receipt: {pair}')
    for row in rows:
        if row.get('xcpd_status') == 'success':
            app.verify_final_output_files(row)
        elif row.get('xcpd_status') != 'skipped_insufficient_time' and not (
                row['pre_xcpd_qc_status'] == 'fail' and row.get('xcpd_status') == 'skipped_pre_qc_fail'):
            raise ValueError(f'Incomplete XCP-D execution: {pair}')
    return rows


def report_processed(output, pairs, app, events):
    if events is not None and events.console is not None:
        events.emit('work', 'Verifying results and publishing derivatives')
    participants, counts = verify_processed(output, pairs, app)
    review = app.hub / 'visual_review.tsv'
    held = counts['skipped_pre_qc_fail']
    skipped = counts['skipped_insufficient_time']
    if events is None or events.console is None:
        print(f"XCP-D completed: {counts['success']} · Pre-QC held: {held} · Insufficient time: {skipped} · "
              f"Receipt: {output} · Review: {review}")
        return
    if held:
        events.emit('warning', f'{held:,} runs held by pre-XCP-D QC', count=held)
    if skipped:
        events.emit('warning', f'{skipped:,} runs skipped due to insufficient time', count=skipped)
    derivatives = None
    if counts['success'] and app.cfg.get('fmriprep_root'):
        derivatives = str(derivative_root(output.parent) / 'xcp_d')
    events.emit('verified', '✓ XCP-D receipt and QC records verified', participants=participants,
                accepted=counts['success'], held=held, skipped=skipped, receipt=str(output),
                review=str(review), derivatives=derivatives)


def verify_processed(output, pairs, app, *, persist=True):
    counts = Counter()
    participants = set()
    sources = []
    results = []
    for pair in pairs:
        rows = verified_xcpd_rows(app, pair)
        results.append((pair, rows))
        for row in rows:
            counts[row['xcpd_status']] += 1
            participants.add(row['sub'])
            if row.get('xcpd_status') == 'success' and app.cfg.get('fmriprep_root'):
                attempt = Path(row['xcpd_attempt'])
                sources.append((row['sub'], row['ses'], attempt / 'derivatives',
                                json.loads((attempt / 'output_manifest.json').read_text())))
    receipt = dict(config_id=app.config_id, pairs=list(map(str, pairs)))
    if sources:
        publish_derivatives(processing_study(output.parent), 'xcp_d', sources, folder=output.parent, persist=persist, dataset_links={
            'preprocessed': app.cfg['fmriprep_root'], 'templateflow': app.cfg['templateflow']})
    elif app.cfg.get('fmriprep_root'):
        target = derivative_root(output.parent) / 'xcp_d'
        if target.exists() or target.is_symlink() or (output.parent / 'xcp_d-publication.json').exists():
            raise ValueError('An XCP-D derivative dataset exists without successful runs.')
        if not getattr(app, 'quiet', False):
            print('All XCP-D runs were skipped by QC. No derivative dataset was published.')
    if output.is_file():
        if json.loads(output.read_text()) != receipt:
            raise ValueError('Published inputs differ from the completed XCP-D cohort.')
    _subject_outputs.postprocessing(output.parent, app, results, persist=persist)
    if persist and not output.is_file():
        settings(output, receipt)
    return len(participants), counts
