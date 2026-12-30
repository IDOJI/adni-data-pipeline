"""Run and publish an isolated MRIQC/fMRIPrep case or a cohort of bound pairs."""
import argparse
import fcntl
from importlib import import_module
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import yaml

from support.start._step_paths import derivative_root, step_path
from support.pipeline import _bound_plans as binding
from support.pipeline._preprocessed_pairs import PINNED_IMAGES, case_evidence, handoff_evidence, pair_link
from support.pipeline._shared import read, sha
from support.start._study import LAB, bids_state_dir, existing, fixed_text, read_handoff, settings, template
from support.start._imaging import (
    case_path, check_bids_root, ensure_docker_ready, intake_status, limits, preview, writable_paths,
)
from support.workflow import _imaging_resources as imaging_resources
from support.workflow._imaging_scheduler import allocate_stage, run_jobs

_publish_pairs = import_module('🔴04-preprocessing-fMRIPrep.b-preprocessing.code.sessionwise_preprocessing._03_06_publish_pairs')
archive_id = _publish_pairs.archive_id
publish_verified_pair = _publish_pairs.publish_verified_pair
gate = import_module('🔴04-preprocessing-fMRIPrep.b-preprocessing.code.bids_identity._02_22_prepare_seeded_pair')
continuation = import_module('🔴04-preprocessing-fMRIPrep.b-preprocessing.code.bids_identity._02_23_verify_continuation')


def cohort_plans(receipt, pairs, bids=None, *, selected_keys=None):
    keys = set(existing(pairs).read_text().splitlines()) if pairs else None
    if keys is None and selected_keys is not None:
        keys = set(selected_keys)
    _, plans = binding.verified_plans(receipt, keys)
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


def process_pair(receipt, plan, case, prep):
    config = case / 'pair/verified-config.yaml'
    if not config.exists():
        gate.prepare(receipt, plan['epi_key'], case / 'pair', prep)
    cfg = yaml.safe_load(config.read_text())
    if (cfg['epi_key'] != plan['epi_key'] or Path(cfg['binding_receipt']) != receipt
            or Path(cfg['runtime']) != case / 'pair/processing'
            or any(cfg.get(k) != v for k, v in yaml.safe_load(prep.read_text()).items())):
        raise ValueError(f'Existing case has different inputs or settings: {case}')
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
            gate.dispatch(config, 'run', stage)
            _, record = continuation.latest(runtime, plan['subject'], stage)
        if not continuation.completed(record):
            raise ValueError(f'{stage} did not complete successfully in {runtime}')
        continuation.check_record(record, paths, plan, runtime / 'bids', config=cfg)
        continuation.output_evidence(runtime, plan['subject'], stage)
    return publish_verified_pair(case)


def case_session(case, plan):
    config = case / 'pair/verified-config.yaml'
    cfg = yaml.safe_load(config.read_text()) if config.exists() else None
    return gate.execution_session(plan, cfg)


def session_work(folder, plan, revision, session):
    runtime = case_path(folder, plan) / 'pair/processing'
    root = folder.parent / 'work' if plan.get('session_scheme') == 'image_ids' else runtime / 'work'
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


def run_case(plan, folder, receipt, prep, errors=None, *, cleanup_work=None, quiet=False):
    # A fresh interpreter isolates the seeded backend and the per-case environment.
    link = pair_link(folder, plan)
    ident = dict(subject=plan['ptid'], epi=plan['epi_image_id'], t1=plan['t1_image_id'],
                 session=plan['session'])
    case = case_path(folder, plan)
    command = [sys.executable, '-m', '🔴04-preprocessing-fMRIPrep.b-preprocessing.code.sessionwise_preprocessing._03_01_imaging', str(folder), str(receipt), str(prep)]
    if cleanup_work:
        command.extend(['--cleanup-work', cleanup_work])
    try:
        # Worker diagnostics stay on stderr and container output stays in console.log.
        subprocess.run(command, input=json.dumps(plan), text=True, cwd=LAB, check=True,
                       stdout=subprocess.DEVNULL if quiet else None)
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


def preprocessing_inputs(args, prior):
    bids = None if getattr(args, 'inferred_bids', False) else args.bids
    if args.binding:
        return existing(args.binding), bids

    if prior:
        # A managed link can be retargeted. A separate dataset alongside a pinned cohort is unrelated.
        if args.bids and args.bids.is_symlink():
            bids = args.bids
        return existing(prior['receipt']), bids
    folder = step_path(args.study, 'Step04A')
    if not folder.exists():
        folder = bids_state_dir(args.study)
    candidates = list(folder.glob('*/07.binding-receipt.json'))
    recorded = None if candidates else read_handoff(args.study)
    if recorded:
        action, root, receipt = recorded
        if action != 'bind':
            raise ValueError(f'Run Step 4A for {root} before preprocessing.')
        if bids and bids.expanduser().resolve() != root:
            raise ValueError('The requested BIDS directory does not match the active Step 4A binding.')
        return receipt, root

    default = folder / 'binding/07.binding-receipt.json'
    if len(candidates) > 1:
        raise ValueError('Multiple Step 4A bindings including a non-default receipt. Choose one with --binding.')
    candidate = candidates[0] if candidates else default
    receipt = existing(candidate)
    record = binding.read_json(receipt)
    if (receipt != candidate or not isinstance(record, dict)
            or not record.get('inputs') or not record.get('outputs')
            or Path(record['outputs']['plans']['path']).parent != receipt.parent):
        kind = 'default' if candidate == default else 'non-default'
        raise ValueError(f'Invalid {kind} Step 4A receipt. Check the evidence or choose another --binding.')
    pairing = Path(record['inputs']['pairing_receipt']['path'])
    if pairing != receipt.parent / 'records/pairs.json':
        selection = step_path(args.study, 'Step01') / 'images/07.run-manifest.json'
        if selection.exists() and pairing != selection.resolve():
            raise ValueError('Step 4A binding belongs to another selection. Review and choose the intended --binding.')
    return receipt, args.bids if receipt == default else bids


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


def preprocess(args, folder):
    dry_run = getattr(args, 'dry_run', False)
    prior = json.loads((folder / 'cohort.json').read_text()) if (folder / 'cohort.json').is_file() else {}
    receipt, bids = preprocessing_inputs(args, prior)
    events = getattr(args, 'events', None)
    rich = events is not None and events.console is not None
    if prior and not args.pairs:
        plans = cohort_plans(receipt, None, bids, selected_keys=prior['epi_keys'])
    else:
        plans = cohort_plans(receipt, args.pairs, bids)
    if rich:
        events.emit('start', 'Preprocess pairs', study=str(args.study), original=str(plans[0]['epi']['BIDS_ROOT']),
                    destination=str(folder), batch_id=args.study.name, binding=str(receipt))
        events.emit('check', f'✓ Step 4A binding verified · {len(plans):,} sessions')
    cohort = dict(receipt=str(receipt), sha256=sha(receipt), epi_keys=[p['epi_key'] for p in plans])
    if prior and prior != cohort:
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
    config = folder / 'preprocessing.yaml'
    previous = yaml.safe_load(config.read_text()) if config.exists() else {}
    license_file = existing(args.license or previous.get('freesurfer_license') or args.study / 'license.txt')
    if not dry_run:
        if rich:
            events.emit('work', 'Checking Docker and the installed imaging tools')
        ensure_docker_ready()
    batch = template('local_batch.seeded.example.json')
    if batch['pinned_images'] != PINNED_IMAGES:
        raise ValueError('Preprocessing template and shared image digests disagree.')
    fixed = previous.get('resources')
    if fixed is None and (folder / 'resources.json').exists():
        fixed = json.loads((folder / 'resources.json').read_text())
    revision = previous.get('work_revision') or batch['preprocessing_template'].get('work_revision', 'v1')
    def storage(plan):
        return preprocess_storage(folder, plan, revision)
    mounts = [path for plan in pending for path in storage(plan)]
    allocation = allocate_stage('preprocess', folder, len(pending), fixed_resources=fixed, scratch=mounts,
                                jobs=getattr(args, 'jobs', None), **limits(args))
    if dry_run:
        if rich:
            events.emit('plan', f"Pending {len(pending):,} · Jobs {allocation['concurrent_jobs']} · "
                        f"{allocation['cpus_per_job']} CPUs and {allocation['memory_gib_per_job']} GiB per job")
        else:
            preview('preprocess', allocation)
        return
    prep = batch['preprocessing_template']
    prep['freesurfer_license'] = str(license_file)
    if plans[0].get('session_scheme') == 'image_ids':
        prep['work_root'] = str(args.study / 'work')
    if config.exists():
        prep['resources'] = fixed
    else:
        prep['resources'].update(imaging_resources.tool_resources(allocation, 'workflow_memory_mb'))
    for stage, expected in batch['pinned_images'].items():
        if gate.backend().image_record(prep['images'][stage])['resolved'] != expected:
            raise ValueError(f'Load the pinned {stage} image from the installation guide.')
    fixed_text(config, yaml.safe_dump(prep))
    settings(folder / 'cohort.json', cohort)
    errors = getattr(args, 'errors', None)

    def worker(plan):
        return run_case(plan, folder, receipt, config, errors, cleanup_work=getattr(args, 'cleanup_work', None),
                        quiet=rich)

    def progress(completed, total, published, held, active):
        events.emit('process', 'Processing sessions', completed=completed, total=total,
                    published=published, held=held, active=active)

    if rich:
        events.emit('check', '✓ Docker, pinned images and resource limits checked')
    run_jobs('preprocess', folder, pending, allocation, worker,
             job_path=lambda plan: case_path(folder, plan), job_storage=storage,
             profile_ok=lambda result: result is not None,
             progress=progress if rich else None,
             **limits(args))
    handoff = verified_handoff(folder)
    report_handoff(events, folder, plans, handoff)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('receipt', type=Path)
    parser.add_argument('config', type=Path)
    parser.add_argument('--cleanup-work', nargs='?', const='all', choices=('fmriprep', 'all'))
    args = parser.parse_args()
    publish_case(json.load(sys.stdin), args.folder, args.receipt, args.config, cleanup_work=args.cleanup_work)
