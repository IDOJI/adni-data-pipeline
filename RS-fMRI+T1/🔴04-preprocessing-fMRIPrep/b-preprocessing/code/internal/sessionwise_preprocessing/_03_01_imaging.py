"""Run and publish an isolated MRIQC/fMRIPrep case or a cohort of bound pairs."""
import argparse
from copy import deepcopy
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
import time
from threading import Lock, Thread
from tempfile import NamedTemporaryFile

import yaml

from support.start._error_log import append_errors, failure_folder, new_error_sheet
from support.start import _subject_outputs
from support.start._step_paths import derivative_root, public_output, work_area
from support.pipeline import _preprocessing_inputs as inputs
from support.pipeline._preprocessed_pairs import PINNED_IMAGES, case_evidence, handoff_evidence, pair_link
from support.pipeline._shared import read, read_json, sha
from support.start._study import LAB, existing, fixed_text, settings, template
from support.start._imaging import (
    case_path, check_bids_root, ensure_docker_ready, intake_status, limits, preparation_receipt, preview, writable_paths,
)
from support.workflow import _imaging_resources as imaging_resources
from support.workflow._imaging_scheduler import allocate_stage, frozen_limits, run_jobs

_publish_pairs = import_module('🔴04-preprocessing-fMRIPrep.b-preprocessing.code.optional.sessionwise.03_06_publish_pairs')
archive_id = _publish_pairs.archive_id
publish_verified_pair = _publish_pairs.publish_verified_pair
gate = import_module('🔴04-preprocessing-fMRIPrep.b-preprocessing.code.optional.sessionwise.02_22_prepare_seeded_pair')
continuation = import_module('🔴04-preprocessing-fMRIPrep.b-preprocessing.code.internal.bids_identity._02_23_verify_continuation')


def cohort_plans(receipt, pairs, bids=None, *, selected_keys=None):
    keys = set(existing(pairs).read_text().splitlines()) if pairs else None
    if keys is None and selected_keys is not None:
        keys = set(selected_keys)
    record, plans = inputs.verified_plans(receipt, keys)
    if pairs and record.get('version') == inputs.VERSION:
        if keys != {p['epi_key'] for p in [*record['plans'], *record['skipped']]}:
            raise ValueError('Selected EPI keys differ from the existing preprocessing study.')
    return check_cohort(plans, bids)


def check_cohort(plans, bids):
    if not plans:
        raise ValueError('No verified pairs for imaging.')
    if bids is None and 'BIDS_ROOT' in plans[0]['epi']:
        bids = Path(plans[0]['epi']['BIDS_ROOT'])
    if bids is not None:
        check_bids_root(plans, bids)
    schemes = {p.get('session_scheme') for p in plans}
    if len(schemes) != 1:
        raise ValueError('Bound cohort mixes different BIDS session schemes.')
    paired = schemes == {'image_ids'}
    prefix = '' if paired else 'ADNI'
    if any(p['subject'] != prefix + p['ptid'].replace('_', '') for p in plans):
        raise ValueError('The BIDS subject label must match the verified ADNI participant.')
    if paired:
        for plan in plans:
            archive_id(plan, gate.verified_pair_dates(plan))
    pair_key = ('epi_image_id',) if paired else ('ptid', 'date')
    for fields in (pair_key, ('subject', 'session')):
        identities = {tuple(p[f] for f in fields) for p in plans}
        if len(identities) != len(plans):
            raise ValueError('Multiple scans share a pair or BIDS visit. Review and supply --pairs.')
    return plans


def report_stage(stage):
    if status_fd is not None:
        try:
            os.write(status_fd, (stage + '\n').encode())
        except OSError:
            pass  # A disconnected terminal must not interrupt a scan.


status_fd = None


def process_pair(receipt, plan, case, prep):
    config = case / 'pair/verified-config.yaml'
    if not config.exists():
        gate.prepare(receipt, plan['epi_key'], case / 'pair', prep)
    cfg = yaml.safe_load(config.read_text())
    if (cfg['epi_key'] != plan['epi_key'] or Path(cfg['binding_receipt']) != receipt
            or Path(cfg['runtime']) != case / 'pair/processing'
            or any(cfg.get(k) != v for k, v in yaml.safe_load(prep.read_text()).items())):
        raise ValueError(f'Existing case has different inputs or settings: {case}')
    report_stage('intake')
    gate.dispatch(config, 'intake')
    runtime = Path(cfg['runtime'])
    if not intake_status(case, plan, gate.execution_session(plan, cfg))[0]:
        print(f"Held by intake: {plan['epi_key']} (see {runtime / 'results/step5'})", flush=True)
        return None
    paths = gate.backend().paths_for(cfg, cfg['runs'][0])
    for stage in continuation.STAGES:
        _, record = continuation.latest(runtime, plan['subject'], stage)
        if not continuation.completed(record):
            if record and record.get('status') != 'failed':
                raise ValueError(f'Inspect the existing {stage} execution in {runtime}')
            report_stage(stage)
            gate.dispatch(config, 'run', stage)
            _, record = continuation.latest(runtime, plan['subject'], stage)
        if not continuation.completed(record):
            raise ValueError(f'{stage} did not complete successfully in {runtime}')
        report_stage(stage + '_check')
        continuation.check_record(record, paths, plan, runtime / 'bids', config=cfg)
        continuation.output_evidence(runtime, plan['subject'], stage)
    report_stage('verify')
    return publish_verified_pair(case)


def case_session(case, plan):
    config = case / 'pair/verified-config.yaml'
    cfg = yaml.safe_load(config.read_text()) if config.exists() else None
    return gate.execution_session(plan, cfg)


def session_work(folder, plan, revision, session):
    runtime = case_path(folder, plan) / 'pair/processing'
    root = work_area(folder) if plan.get('session_scheme') == 'image_ids' else runtime / 'work'
    return {stage: root / stage / revision / ('sub-' + plan['subject']) / ('ses-' + session)
            for stage in continuation.STAGES}


def preprocess_storage(folder, plan, revision):
    case = case_path(folder, plan)
    if case.resolve() != case:
        raise ValueError(f'Redirected acquisition directory: {case}')
    runtime = case / 'pair/processing'
    outputs = runtime / 'derivatives'
    work = session_work(folder, plan, revision, case_session(case, plan))
    publish = [derivative_root(folder) / 'fmriprep'] if plan.get('session_scheme') == 'image_ids' else []
    return writable_paths([*publish, case, case / 'results' / plan['ptid'],
                           outputs / 'fmriprep/sourcedata/freesurfer',
                           *(outputs / stage for stage in continuation.STAGES), *work.values()])


def verified_handoff(folder, *, persist=True):
    result = handoff_evidence(folder, persist=persist)
    if persist:
        settings(folder / 'preprocessed-pairs.json', result)
    return result


def pending_preprocessing(folder, plans):
    pending = []
    for plan in plans:
        case = case_path(folder, plan)
        if not pair_link(folder, plan).is_symlink():
            intake = case / 'pair/processing/results/step5/intake_decisions.tsv'
            if not intake.is_file() or intake_status(case, plan, case_session(case, plan))[0]:
                pending.append(plan)
    return pending


def run_observed(command, options, notify):
    """Use a private pipe for stage changes, independent of the tool logs."""
    reader, writer = os.pipe()
    with os.fdopen(reader) as stream:
        def listen():
            for line in stream:
                notify(line.strip())

        observer = Thread(target=listen, daemon=True)
        observer.start()
        try:
            subprocess.run([*command, '--status-fd', str(writer)], pass_fds=(writer,), **options)
        finally:
            os.close(writer)
            observer.join()


def run_case(plan, folder, receipt, prep, errors=None, *, cleanup_work=None, quiet=False, notify=None):
    # A fresh interpreter isolates the seeded backend and the per-case environment.
    link = pair_link(folder, plan)
    ident = dict(subject=plan['ptid'], epi=plan['epi_image_id'], t1=plan['t1_image_id'],
                 session=plan['session'])
    case = case_path(folder, plan)
    command = [sys.executable, '-m', '🔴04-preprocessing-fMRIPrep.b-preprocessing.code.internal.sessionwise_preprocessing._03_01_imaging', str(folder), str(receipt), str(prep)]
    if cleanup_work:
        command.extend(['--cleanup-work', cleanup_work])
    try:
        # Worker diagnostics stay on stderr and container output stays in console.log.
        options = dict(input=json.dumps(plan), text=True, cwd=LAB, check=True,
                       stdout=subprocess.DEVNULL if quiet else None)
        if notify is None:
            subprocess.run(command, **options)
        else:
            run_observed(command, options, notify)
    except (OSError, subprocess.CalledProcessError) as exc:
        if errors is not None:
            errors.add(f'Preprocessing worker failed: {exc}', evidence=case, **ident)
        raise
    if link.is_symlink():
        return link
    if errors is not None:
        intake = case / 'pair/processing/results/step5/intake_decisions.tsv'
        rows = read(intake) if intake.is_file() else []
        reason = rows[0].get('failed_checks') if rows else ''
        errors.add(reason or 'Held by preprocessing intake', status='Held', evidence=intake, **ident)


def cleanup_session_work(folder, plan, prep, evidence, scope):
    """Remove only the selected work mounts belonging to this verified execution."""
    revision = prep.get('work_revision', 'v1')
    if not re.fullmatch(r'[A-Za-z0-9_-]+', revision) or not re.fullmatch(r'[A-Za-z0-9]+', plan['subject']):
        raise ValueError('Invalid work revision or subject')
    runtime = case_path(folder, plan) / 'pair/processing'
    if (runtime / 'pipeline.lock').exists():
        raise ValueError(f'Runtime is locked: {runtime}')
    work = session_work(folder, plan, revision, evidence['session'])
    if scope == 'fmriprep':
        work = {'fmriprep': work['fmriprep']}
    elif scope != 'all':
        raise ValueError(f'Invalid cleanup scope: {scope}')
    # Check every selected cache before deleting any. The worker still holds preprocessing.lock.
    for stage, path in work.items():
        if path.resolve() != path or path.is_mount():
            raise ValueError(f'Redirected work directory: {path}')
        signature = path / '.cache-signature.json'
        if signature.is_symlink() or not signature.is_file():
            raise ValueError(f'Missing or redirected cache signature: {signature}')
        record = json.loads(Path(evidence['executions'][stage]['record']).read_text())
        command = record.get('command', [])
        if f'type=bind,src={path},dst=/work' not in command:
            raise ValueError(f'Work directory differs from the recorded mount: {path}')
        filters = runtime / 'filters' / f"sub-{plan['subject']}_ses-{evidence['session']}_{stage}.json"
        expected = dict(command=command, input_sha256=record['input_before'],
                        runner_sha256=record['runner_sha256'], filter_sha256=sha(filters))
        if json.loads(signature.read_text()) != expected:
            raise ValueError(f'Work cache differs from the completed execution: {path}')
    for root in (runtime / 'derivatives', Path(evidence['pair'])):
        for link in root.rglob('*'):
            if link.is_symlink() and any(link.resolve().is_relative_to(path) for path in work.values()):
                raise ValueError(f'Derivative depends on work: {link}')
    for path in work.values():
        shutil.rmtree(path)
        print(f'Removed preprocessing work: {path}', flush=True)


def publish_case(plan, folder, receipt, prep, *, cleanup_work=None):
    case = case_path(folder, plan)
    case.mkdir(parents=True, exist_ok=True)
    with (case / 'preprocessing.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError(f'Another preprocessing worker owns {case}') from exc
        target = process_pair(receipt, plan, case, prep)
        if target is None:
            return
        link = pair_link(folder, plan)
        if target != case_path(folder, plan) / 'results' / link.parent.name / link.name:
            raise ValueError(f'Unexpected published archive: {target}')
        link.parent.mkdir(parents=True, exist_ok=True)
        if not link.is_symlink():
            link.symlink_to(target, target_is_directory=True)
        if link.resolve() != target:
            raise ValueError(f'Unexpected existing archive at {link}')
        if not cleanup_work:
            return
        config = yaml.safe_load(prep.read_text())
        evidence = case_evidence(folder, receipt, plan, config, compare_runtime=True)
        if evidence['status'] == 'published':
            try:
                cleanup_session_work(folder, plan, config, evidence, cleanup_work)
            except (OSError, ValueError, RuntimeError) as exc:
                print(f'Warning: work cleanup incomplete for {link.name}: {exc}', file=sys.stderr, flush=True)


def preprocessing_inputs(args, folder, prior, correction, timing='on'):
    """Prefer verified preparation for new runs and preserve the input choice on retries."""
    bids = args.bids
    direct = (folder / inputs.MANIFEST).exists()
    if direct and args.binding and not prior:
        raise ValueError('This run already recorded direct Step 3 inputs. Use a fresh output for --binding.')
    binding = args.binding or prior.get('receipt')
    if bids and not bids.expanduser().is_dir() and not binding:
        raise ValueError(f'Missing Step 3 input folder: {bids}. Check --bids or PREVIOUS_STEP.')
    if not binding and bids and not direct:
        binding = preparation_receipt(args.study, bids)
    if binding:
        receipt = existing(binding)
        if not prior and read_json(receipt).get('version') == inputs.VERSION:
            raise ValueError('Use a Step 4A receipt for --binding, not a Step 3 input list.')
        if prior and getattr(args, 'inferred_bids', False) and bids and not bids.is_symlink():
            bids = None
        if prior and (str(receipt) != prior['receipt'] or sha(receipt) != prior['sha256']):
            raise ValueError('Input record differs from the existing preprocessing study.')
        if prior and not args.pairs:
            plans = cohort_plans(receipt, None, bids, selected_keys=prior['epi_keys'])
        else:
            plans = cohort_plans(receipt, args.pairs, bids)
        return receipt, plans, None, {}
    if not bids:
        raise ValueError('Choose a Step 3 BIDS directory with --bids or an existing receipt with --binding.')
    root = bids.expanduser().resolve()
    if any(path.is_relative_to(root) or root.is_relative_to(path) for path in (folder, public_output(folder))):
        raise ValueError('Keep the Step 4B output folder separate from the Step 3 dataset.')
    keys = set(existing(args.pairs).read_text().splitlines()) if args.pairs else None
    record, files = inputs.step3_inputs(root, keys, correction, timing)
    plans = check_cohort(record['plans'], root) if record['plans'] else []
    return folder / inputs.MANIFEST, plans, record, files


def report_missing_metadata(folder, record, paths):
    """Summarize the original selection once, including sessions excluded before intake."""
    skipped, uncorrected = [], []
    for path in sorted(paths.values()):
        image = read_json(path)
        if (image.get('slice_timing_correction', 'on') == 'on' and image['decision'] == 'skipped'
                and image['reason'] == 'Missing SliceTiming'):
            rows = skipped
        elif (image['epi_correction'] == 'on' and image['decision'] == 'preprocess'
              and image['sdc'] == 'none' and image['reason'] == 'Missing PhaseEncodingDirection'):
            rows = uncorrected
        else:
            continue
        rows.append((image['ptid'], 'I' + image['epi_image_id'], image['date'], 'I' + image['t1_image_id'],
                     image['t1_date'], image['batch_id'], image['reason']))
    if not skipped and not uncorrected:
        return

    from openpyxl import load_workbook

    headers = ('Subject ID', 'EPI Image ID', 'EPI Date', 'T1 Image ID', 'T1 Date', 'Batch ID', 'Reason')
    sheets = {'Preprocessing Skipped': skipped, 'EPI Correction Skipped': uncorrected}
    target = failure_folder(public_output(folder)) / 'failed_scans.xlsx'
    if target.resolve() != target or target.is_symlink():
        raise ValueError(f'Redirected failure report: {target}')
    if target.exists():
        existing_report = load_workbook(target, read_only=True)
        try:
            if existing_report.sheetnames != list(sheets) or any(
                    list(existing_report[name].values) != [headers, *rows] for name, rows in sheets.items()):
                from hashlib import sha256
                key = sha256(json.dumps(sheets).encode()).hexdigest()[:16]
                target = target.with_name(f'failed_scans-{key}.xlsx')
                if target.is_symlink():
                    raise ValueError(f'Redirected failure report: {target}')
                if target.exists():
                    return
            else:
                return
        finally:
            existing_report.close()
    bids = Path(record['bids_root'])
    if target.parent.is_relative_to(bids) or bids.is_relative_to(target.parent):
        raise ValueError('Keep failure reports separate from BIDS.')
    workbook = None
    for title, rows in sheets.items():
        sheet = new_error_sheet(headers, (18, 17, 15, 17, 15, 28, 42), workbook=workbook, title=title)
        append_errors(sheet, rows, len(headers))
        workbook = sheet.parent
    with NamedTemporaryFile(dir=folder, suffix='.xlsx') as temporary:
        workbook.save(temporary)
        target.parent.mkdir(mode=0o700, exist_ok=True)
        os.link(temporary.name, target)


def report_selection(args, record, plans, dry_run):
    events = getattr(args, 'events', None)
    if record is None:
        return
    skipped = record['skipped']
    for item in skipped:
        message = f"Skipping {item['epi_key']} · {item['reason']}"
        if events and events.console:
            events.emit('warning', message)
        else:
            print(message, file=sys.stderr)
        if not dry_run:
            args.errors.add(item['reason'], status='Skipped', subject=item['ptid'], epi=item['epi_image_id'],
                            t1=item['t1_image_id'], session=item['session'], evidence=item['bold_json'])
    syn = sum(plan['sdc'] == 'syn' for plan in plans)
    missing = sum(plan['epi_correction'] == 'on' and not plan['phase_encoding_direction'] for plan in plans)
    message = (f"Step 3 · {len(plans)} ready · {len(skipped)} skipped · "
               f"SyN requested for {syn} · without correction {len(plans) - syn} "
               f"({missing} skipped for missing PhaseEncodingDirection)")
    if events and events.console:
        events.emit('check', f'Step 3 inputs · {len(plans)} ready · {len(skipped)} skipped')
        events.emit('check', f'EPI distortion correction · SyN {syn} · Off {len(plans) - syn}'
                    + (f' · Missing phase direction {missing}' if missing else ''))
    else:
        print(message)


def report_handoff(events, folder, plans, handoff):
    published = len(handoff['pairs'])
    held = len(plans) - published
    receipt = folder / 'preprocessed-pairs.json'
    if events is None or events.console is None:
        print(f"Preprocessing complete. Published {published} of {len(plans)} acquisitions. "
              f"Held: {held}. Receipt: {receipt}")
        return
    if held:
        events.emit('warning', f'{held:,} sessions held by intake', count=held)
    events.emit('verified', '✓ Preprocessing receipt and case evidence verified',
                participants=len({plan['ptid'] for plan in plans}), accepted=published,
                held=held, receipt=str(receipt))


def correction_option(args, previous, recorded, name, label):
    """A saved run without an explicit setting used the original on default."""
    value = getattr(args, name, None) or previous.get(name, recorded.get(name, 'on'))
    if value not in ('on', 'off'):
        raise ValueError(f'Choose on or off for {label} correction.')
    if any(source and source.get(name, 'on') != value for source in (previous, recorded)):
        raise ValueError(f'{label} correction differs from the existing run. Use the original setting.')
    return value


def waiting_for_memory(folder):
    """Recognize an older allocation saved before any worker was admitted."""
    resources = folder / 'resources'
    schedule = resources / 'preprocess-schedule.jsonl'
    if not schedule.is_file() or schedule.is_symlink() or resources.is_symlink():
        return False
    for path in (folder / 'cases', folder / 'derivatives', folder / 'resources.json',
                 resources / 'preprocess-profile.json'):
        if path.exists() or path.is_symlink():
            return False
    with schedule.open() as stream:
        return schedule.stat().st_size > 0 and all(
            row['event'] == 'admission' and row['active_jobs'] == row['available_slots'] == 0
            and row['pending_jobs'] > 0 and 'memory' in row['limiting_factors']
            for row in map(json.loads, stream))


def participant_inputs(args, public, previous):
    # Preserve each person's own correction options when resuming without flags.
    defaults = (args.epi_correction or 'on', args.slice_timing_correction or 'on')
    options = {}
    for ptid, folder in previous.items():
        saved = folder / inputs.MANIFEST
        if saved.is_file():
            record = read_json(saved)
            options[ptid] = (args.epi_correction or record['epi_correction'],
                             args.slice_timing_correction or record.get('slice_timing_correction', 'on'))
    for correction, timing in sorted({defaults, *options.values()}):
        receipt, plans, record, files = preprocessing_inputs(args, public, {}, correction, timing)
        grouped = {}
        for plan in plans:
            grouped.setdefault(plan['ptid'], []).append(plan)
        if record:
            for item in record['skipped']:
                grouped.setdefault(item['ptid'], [])
        for ptid, selected in sorted(grouped.items()):
            if options.get(ptid, defaults) != (correction, timing):
                continue
            if record is None:
                yield ptid, (receipt, selected, None, {})
                continue
            skipped = [item for item in record['skipped'] if item['ptid'] == ptid]
            rows = selected + skipped
            names = {f"I{item['epi_image_id']}.json" for item in rows}
            subject = 'sub-' + rows[0]['subject']
            sources = {k: v for k, v in record['inputs'].items()
                       if k in ('description', 'verification', subject, subject + '_mapping', 'record_' + subject)}
            scoped = dict(record, plans=selected, skipped=skipped, inputs=sources,
                          image_records={name: record['image_records'][name] for name in names})
            yield ptid, (None, selected, scoped, {name: files[name] for name in names})


@dataclass
class PendingPreprocessing:
    folder: Path
    receipt: Path
    plans: list
    pending: list
    previous: dict
    fixed: dict | None
    unstarted: bool
    correction: str
    timing: str
    prep: dict
    config_lock: Lock = field(default_factory=Lock)

    @property
    def config(self):
        return self.folder / 'preprocessing.yaml'

    def storage(self, plan):
        return preprocess_storage(self.folder, plan, self.prep.get('work_revision', 'v1'))

    def save_allocation(self, resources):
        # A queued participant may never start if another worker fails. Freeze its
        # settings only at admission, once even when two sessions start together.
        with self.config_lock:
            if self.config.exists() and not self.unstarted:
                return
            self.prep['resources'].update(resources)
            self.write_config()
            self.unstarted = False

    def write_config(self):
        content = yaml.safe_dump(self.prep)
        if self.unstarted:
            # Replace only the provisional quota, after validating every saved setting.
            if self.previous != yaml.safe_load(self.config.read_text()):
                raise ValueError('Preprocessing settings changed while waiting for memory.')
            with NamedTemporaryFile(mode='w', dir=self.folder, delete=False) as stream:
                stream.write(content)
            Path(stream.name).replace(self.config)
        else:
            fixed_text(self.config, content)


def prepare_participant(args, folder, selection, *, multiple):
    dry_run = getattr(args, 'dry_run', False)
    prior = json.loads((folder / 'cohort.json').read_text()) if (folder / 'cohort.json').is_file() else {}
    config = folder / 'preprocessing.yaml'
    if config.is_symlink():
        raise ValueError(f'Redirected Step 4B configuration: {config}')
    previous = yaml.safe_load(config.read_text()) if config.exists() else {}
    saved = folder / inputs.MANIFEST
    if saved.is_symlink():
        raise ValueError(f'Redirected Step 3 input record: {saved}')
    recorded = read_json(saved) if saved.is_file() else {}
    correction = correction_option(args, previous, recorded, 'epi_correction', 'EPI')
    timing = correction_option(args, previous, recorded, 'slice_timing_correction', 'Slice timing')
    legacy = recorded and 'slice_timing_correction' not in recorded
    if selection is None:
        receipt, plans, record, files = preprocessing_inputs(args, folder, prior, correction, None if legacy else timing)
    else:
        receipt, plans, record, files = selection
        receipt = receipt or saved
        if prior and (str(receipt) != prior['receipt'] or sha(receipt) != prior['sha256']):
            raise ValueError('Input record differs from the existing preprocessing study.')
    events = getattr(args, 'events', None)
    rich = events is not None and events.console is not None
    if rich:
        original = record['bids_root'] if record else plans[0]['epi']['BIDS_ROOT']
        rows = plans + (record['skipped'] if record else [])
        participants = sorted({p['ptid'] for p in rows})
        scans = [dict(label=f"Session {p['session']} · BOLD I{p['epi_image_id']} · T1w I{p['t1_image_id']}",
                      BOLD=p['epi']['BIDS_NIFTI_PATH'], T1w=p['t1']['BIDS_NIFTI_PATH']) for p in plans]
        destination = folder.parents[1] if folder.parent.name == '.execution' else public_output(folder)
        if multiple:
            destination = destination.parent
        events.emit('start', 'Preprocess pairs', study=str(args.study), original=original,
                    destination=str(destination), participant=', '.join(participants), scans=scans,
                    work_folder=str(folder), binding=str(receipt))
        if not record:
            events.emit('check', f'✓ Recorded inputs verified · {len(plans):,} sessions')
    elif not record and receipt != saved:
        print(f'Step 4A · {len(plans)} verified pairs · {receipt}')
    if recorded and record and recorded != record:
        raise ValueError('Step 3 inputs or EPI correction differ from the saved input list.')
    if record and not dry_run:
        for name, path in inputs.image_paths(folder, record).items():
            if path.resolve() != path:
                raise ValueError(f'Redirected Step 4B image record: {path}')
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            fixed_text(path, files[name])
    if not dry_run and receipt == saved:
        paths = inputs.image_records(folder, record or recorded)
        if record:
            settings(receipt, record)
        report_missing_metadata(folder, record or recorded, paths)
    report_selection(args, record, plans, dry_run)
    if record and not plans:
        if not dry_run:
            _subject_outputs.preprocessing(folder, dict(acquisitions=[], skipped=record['skipped']), record,
                                           persist=True)
        if rich:
            events.emit('plan' if dry_run else 'warning', 'All selected sessions skipped')
        return
    keys = [p['epi_key'] for p in plans]
    if prior and prior['epi_keys'] != keys:
        raise ValueError('Bound cohort differs from the existing preprocessing study.')
    pending = pending_preprocessing(folder, plans)
    if (folder / 'preprocessed-pairs.json').is_file() or (not pending and prior):
        handoff = verified_handoff(folder, persist=not dry_run)
        if dry_run:
            if rich:
                events.emit('plan', 'No acquisitions are pending')
            else:
                print('Dry run: no acquisitions are pending.')
        else:
            report_handoff(events, folder, plans, handoff)
        return
    license_file = existing(args.license or previous.get('freesurfer_license') or args.study / 'license.txt')
    fixed = previous.get('resources')
    if fixed is None and (folder / 'resources.json').exists():
        fixed = json.loads((folder / 'resources.json').read_text())
    jobs = getattr(args, 'jobs', None)
    unstarted = bool(prior and fixed and jobs is None and waiting_for_memory(folder))
    return PendingPreprocessing(folder, receipt, plans, pending, previous, fixed, unstarted, correction, timing,
                                {'freesurfer_license': str(license_file)})


def prepare_settings(run, template_settings):
    folder, previous, fixed = run.folder, run.previous, run.fixed
    prep = deepcopy(template_settings)
    prep.update(run.prep)
    if not previous or 'epi_correction' in previous:
        prep['epi_correction'] = run.correction
    if not previous or 'slice_timing_correction' in previous:
        prep['slice_timing_correction'] = run.timing
    if run.plans[0].get('session_scheme') == 'image_ids':
        prep['work_root'] = str(work_area(folder))
    if run.config.exists():
        prep['resources'] = fixed.copy()
        fixed_text(run.config, yaml.safe_dump(prep))
    run.prep = prep
    settings(folder / 'cohort.json', dict(receipt=str(run.receipt), sha256=sha(run.receipt),
                                          epi_keys=[p['epi_key'] for p in run.plans]))


def preprocess(args, folder, selection=None):
    preprocess_batch(args, [(folder, selection)])


def preprocess_batch(args, participants):
    """Share one resource budget across participants with compatible saved quotas."""
    groups = {}
    for folder, selection in participants:
        if folder.parent.name == '.execution':
            args.error_subject = folder.parents[1].name
        run = prepare_participant(args, folder, selection, multiple=len(participants) > 1)
        if run is not None:
            quota = frozen_limits(run.fixed) if run.fixed and not run.unstarted else None
            groups.setdefault(quota, []).append(run)
    args.error_subject = ''
    if not groups:
        return
    events = getattr(args, 'events', None)
    rich = events is not None and events.console is not None
    dry_run = getattr(args, 'dry_run', False)
    if not dry_run:
        if rich:
            events.emit('work', 'Checking Docker and the installed imaging tools')
        ensure_docker_ready()
    batch = template('local_batch.seeded.example.json')
    if batch['pinned_images'] != PINNED_IMAGES:
        raise ValueError('Preprocessing template and shared image digests disagree.')
    if not dry_run:
        for stage, expected in batch['pinned_images'].items():
            if gate.backend().image_record(batch['preprocessing_template']['images'][stage])['resolved'] != expected:
                raise ValueError(f'Load the pinned {stage} image from the installation guide.')
    for quota, runs in groups.items():
        run_queue(args, runs, runs[0].fixed if quota else None, batch['preprocessing_template'])


def run_queue(args, runs, fixed, template_settings):
    events = getattr(args, 'events', None)
    rich = events is not None and events.console is not None
    jobs = getattr(args, 'jobs', None)
    # Give each participant a turn before taking a second session from anyone.
    pending = [plan for wave in zip_longest(*(run.pending for run in runs)) for plan in wave if plan is not None]
    owners = {p['epi_key']: run for run in runs for p in run.pending}
    if len(owners) != len(pending):
        raise ValueError('Multiple preprocessing sessions share an EPI key.')

    def storage(plan):
        return owners[plan['epi_key']].storage(plan)

    def case(plan):
        return case_path(owners[plan['epi_key']].folder, plan)

    for run in runs:
        run.prep['work_revision'] = run.previous.get('work_revision') or template_settings.get('work_revision', 'v1')
    mounts = [path for plan in pending for path in storage(plan)]
    folder = runs[0].folder
    allocation = allocate_stage('preprocess', folder, len(pending), fixed_resources=fixed,
                                scratch=mounts, jobs=jobs, **limits(args))
    if getattr(args, 'dry_run', False):
        if rich:
            message = (f"Pending {len(pending):,} · Jobs {allocation['concurrent_jobs']} · "
                       f"{allocation['cpus_per_job']} CPUs and {allocation['memory_gib_per_job']} GiB per job")
            if allocation.get('available_jobs') == 0 and 'memory' in allocation['limiting_factors']:
                available = allocation['available_memory_bytes'] / imaging_resources.GIB
                message += f" · Waiting for RAM ({available:.1f} GiB available)"
            events.emit('plan', message)
        else:
            preview('preprocess', allocation)
        return
    for run in runs:
        args.error_subject = run.plans[0]['ptid'] if run.folder.parent.name == '.execution' else ''
        prepare_settings(run, template_settings)
    args.error_subject = ''

    resources = {}

    def set_resources(plan):
        resources.update(imaging_resources.tool_resources(plan, 'workflow_memory_mb'))
        if len(runs) == 1:
            runs[0].save_allocation(resources)

    prepare_first = None
    if fixed is None and jobs is None:
        prepare_first = set_resources
    else:
        set_resources(allocation)
    errors = getattr(args, 'errors', None)

    def worker(plan):
        def notify(stage):
            display.transition(plan['epi_key'], stage)

        if rich:
            notify('prepare')
        try:
            run = owners[plan['epi_key']]
            run.save_allocation(resources)
            result = run_case(plan, run.folder, run.receipt, run.config, errors,
                              cleanup_work=getattr(args, 'cleanup_work', None),
                              quiet=rich, notify=notify if rich else None)
        except BaseException:
            if rich:
                notify('failed')
            raise
        if rich:
            notify('published' if result is not None else 'held')
        return result

    def progress(completed, total, published, held, active):
        events.emit('process', 'Processing sessions', completed=completed, total=total,
                    published=published, held=held, active=active)

    if rich:
        events.emit('check', '✓ Docker, pinned images and resource limits checked')
    display = None
    if rich:
        logs = {p['epi_key']: case(p) / 'pair/processing/logs' for p in pending}
        display = events.console.begin_sessions(pending, logs)
    try:
        run_jobs('preprocess', folder, pending, allocation, worker,
                 job_path=case, job_storage=storage,
                 profile_ok=lambda result: result is not None,
                 progress=progress if rich else None, prepare_first=prepare_first,
                 on_wait=display.waiting if rich else None, **limits(args))
        if rich:
            display.final_check = time.monotonic()
        handoffs = []
        for run in runs:
            args.error_subject = run.plans[0]['ptid'] if run.folder.parent.name == '.execution' else ''
            handoffs.append(verified_handoff(run.folder))
        args.error_subject = ''
    finally:
        if rich:
            events.console.stop_progress()
    for run, handoff in zip(runs, handoffs):
        report_handoff(events, run.folder, run.plans, handoff)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('receipt', type=Path)
    parser.add_argument('config', type=Path)
    parser.add_argument('--cleanup-work', nargs='?', const='all', choices=('fmriprep', 'all'))
    parser.add_argument('--status-fd', type=int)
    args = parser.parse_args()
    status_fd = args.status_fd
    publish_case(json.load(sys.stdin), args.folder, args.receipt, args.config, cleanup_work=args.cleanup_work)
