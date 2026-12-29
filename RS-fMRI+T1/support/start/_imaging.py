"""Run the seeded, verified ADNI imaging route and publish a shared QC table."""
import argparse
from collections import Counter, defaultdict
from importlib import import_module
import sys
from pathlib import Path
import csv
from copy import copy
import fcntl
from io import StringIO
import json
import os
import platform
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Lock
import time

import yaml

from ._study import LAB, PIPELINE, existing, fixed_text, read_handoff, settings, template
from ._derivatives import publish as publish_derivatives, raw_reference
from support.pipeline._shared import read, sha
from support.workflow import _imaging_resources as imaging_resources
from support.workflow._imaging_scheduler import allocate_stage, run_jobs
binding = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code.bids_identity._02_26_bind_pairs')
_publish_pairs = import_module('🔴04-preprocessing-fMRIPrep.b-preprocessing.code.sessionwise_preprocessing._03_06_publish_pairs')
archive_id = _publish_pairs.archive_id
publish_verified_pair = _publish_pairs.publish_verified_pair

gate = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code.bids_identity._02_22_prepare_seeded_pair')
continuation = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code.bids_identity._02_23_verify_continuation')


def check_bids_root(plans, bids):
    root = bids.expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f'Missing BIDS directory: {root}')
    verified_roots = {Path(plan[scan]['BIDS_ROOT']).resolve() for plan in plans for scan in ('epi', 't1')}
    if verified_roots != {root}:
        raise ValueError(f'BIDS directory does not match the verified pairs: {root}. '
                         'Use the matching Step 4A receipt with --binding.')
    if not (root / 'dataset_description.json').is_file():
        raise ValueError(f'Missing BIDS dataset_description.json: {root}')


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


def docker_engine_error(timeout):
    try:
        result = subprocess.run(
            ['docker', 'info', '--format', '{{.OSType}}'],
            capture_output=True, text=True, timeout=timeout,
        )
    except FileNotFoundError:
        return 'Docker CLI is unavailable on PATH'
    except subprocess.TimeoutExpired:
        return 'docker info did not respond'
    if result.returncode == 0:
        if result.stdout.strip() != 'linux':
            raise ValueError('Imaging requires a Docker engine running Linux containers.')
        return ''
    return result.stderr.strip() or result.stdout.strip() or f'docker info exited with {result.returncode}'


def docker_start_command():
    if sys.platform == 'darwin':
        return ['/usr/bin/open', '-g', '-j', '-b', 'com.docker.docker']
    if sys.platform != 'linux':
        raise ValueError('Run imaging on macOS, Linux, or in a WSL 2 terminal on Windows.')
    if 'microsoft' in platform.release().lower() and shutil.which('docker.exe'):
        return ['docker.exe', 'desktop', 'start', '--detach']

    endpoint = os.environ.get('DOCKER_HOST') if not os.environ.get('DOCKER_CONTEXT') else None
    if not endpoint:
        result = subprocess.run(
            ['docker', 'context', 'inspect', '--format', '{{.Endpoints.docker.Host}}'],
            capture_output=True, text=True, timeout=5,
        )
        if result.returncode:
            raise ValueError(f'Cannot inspect the selected Docker context. {result.stderr.strip()}')
        endpoint = result.stdout.strip()
    if not endpoint.startswith('unix://'):
        raise ValueError('The selected Docker endpoint is unavailable. Start its engine on the host.')

    command = ['systemctl', '--no-ask-password', '--no-block']
    if '/.docker/desktop/' in endpoint:
        return [*command, '--user', 'start', 'docker-desktop']
    if endpoint.startswith('unix:///run/user/'):
        return [*command, '--user', 'start', 'docker.service']
    return [*command, 'start', 'docker.service']


def ensure_docker_ready():
    problem = docker_engine_error(timeout=5)
    if not problem:
        return

    try:
        command = docker_start_command()
    except FileNotFoundError as exc:
        raise ValueError(f'{problem}. Install Docker and configure it for this terminal.') from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError(f'{problem}. Docker context lookup timed out.') from exc
    print('Starting Docker in the background. Waiting for the engine...', flush=True)
    try:
        launch = subprocess.run(command, capture_output=True, text=True, timeout=15)
    except FileNotFoundError as exc:
        raise ValueError(f'{command[0]} is unavailable. Start Docker for this terminal and retry.') from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError(f'Docker startup command timed out: {command[0]}') from exc
    if launch.returncode:
        detail = launch.stderr.strip() or launch.stdout.strip() or f'{command[0]} exited with {launch.returncode}'
        raise ValueError(f'Could not start Docker: {detail}')

    deadline = time.monotonic() + 180
    while (remaining := deadline - time.monotonic()) > 0:
        problem = docker_engine_error(timeout=min(5, remaining))
        if not problem:
            print('Docker is ready.', flush=True)
            return
        time.sleep(min(2, max(0, deadline - time.monotonic())))
    raise ValueError(f'Docker did not become ready within 180 seconds. Check the selected context. {problem}')


def limits(args):
    return {name: getattr(args, name, None) for name in ('max_cpus', 'max_memory_gib', 'max_jobs')}


def case_path(folder, plan):
    image = str(plan['epi_image_id'])
    if not image.isdecimal():
        raise ValueError('Expected a numeric verified EPI Image ID.')
    return folder / 'cases' / ('I' + image)


def pair_link(folder, plan):
    return folder / 'results' / plan['ptid'] / archive_id(plan, gate.verified_pair_dates(plan))


def case_session(case, plan):
    config = case / 'pair/verified-config.yaml'
    cfg = yaml.safe_load(config.read_text()) if config.exists() else None
    return gate.execution_session(plan, cfg)


def writable_paths(paths):
    """Resolve existing redirects before probing an acquisition's writable mounts."""
    result = []
    for path in paths:
        for component in (path, *path.parents):
            if component.is_symlink() and not component.exists():
                raise ValueError(f'Writable mount is unavailable: {component}')
        result.append(path.resolve())
    return list(dict.fromkeys(result))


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
    publish = [folder.parent / 'derivatives/fmriprep'] if plan.get('session_scheme') == 'image_ids' else []
    return writable_paths([*publish, case, case / 'results' / plan['ptid'],
                           outputs / 'fmriprep/sourcedata/freesurfer',
                           *(outputs / stage for stage in continuation.STAGES), *work.values()])


def planned_xcpd_work(app, row):
    attempt, record = app.latest(row)
    resuming = bool(record and record['status'] in ('prepared', 'running'))
    if not resuming:
        attempt, _ = app.plan_attempt(row)
    attempt_work = import_module('🔴05-postprocessing-XCP-D.code.xcpd_integrated_qc._04_02_run_xcpd').attempt_work
    return attempt, attempt_work(app.cfg, row, attempt), resuming


def postprocess_storage(app, row):
    attempt, work, _ = planned_xcpd_work(app, row)
    publish = [Path(app.cfg['fmriprep_root']).with_name('xcp_d')] if app.cfg.get('fmriprep_root') else []
    return writable_paths([*publish, app.attempt_root(row), attempt, work, attempt / 'derivatives'])

def intake_status(case, plan, session):
    path = case / 'pair/processing/results/step5/intake_decisions.tsv'
    rows = read(path, ('sub', 'ses', 'strict_upstream_eligible'))
    if len(rows) != 1 or (rows[0]['sub'], rows[0]['ses']) != ('sub-' + plan['subject'], 'ses-' + session):
        raise ValueError(f'Intake identity mismatch: {path}')
    eligible = rows[0]['strict_upstream_eligible'].lower()
    if eligible not in ('true', 'false'):
        raise ValueError(f'Invalid intake decision: {path}')
    return eligible == 'true', path


def cohort_inputs(folder):
    cohort = json.loads(existing(folder / 'cohort.json').read_text())
    receipt = existing(cohort['receipt'])
    if sha(receipt) != cohort['sha256']:
        raise ValueError('Preprocessing binding receipt changed.')
    plans_file = json.loads(receipt.read_text())['outputs']['plans']
    if sha(plans_file['path']) != plans_file['sha256']:
        raise ValueError('Bound acquisition plans changed.')
    plans = {plan['epi_key']: plan for plan in binding.read_json(plans_file['path'])}
    keys = cohort['epi_keys']
    if not keys or len(set(keys)) != len(keys) or not set(keys) <= plans.keys():
        raise ValueError('Preprocessing cohort contains unknown or duplicate acquisitions.')
    return receipt, [plans[key] for key in keys]


def case_evidence(folder, receipt, plan, prep, compare_runtime):
    verify_completed_pair = import_module('🔴05-postprocessing-XCP-D.code.xcpd_integrated_qc._04_06_offload_completed').verify_completed_pair

    case = case_path(folder, plan)
    runtime = case / 'pair/processing'
    cfg_path = case / 'pair/verified-config.yaml'
    cfg = yaml.safe_load(existing(cfg_path).read_text())
    if (cfg.get('epi_key') != plan['epi_key'] or cfg.get('binding_receipt_sha256') != sha(receipt)
            or cfg.get('binding_receipt') != str(receipt) or cfg.get('runtime') != str(runtime)
            or case.resolve() != case or any(cfg.get(k) != v for k, v in prep.items())):
        raise ValueError(f'Preprocessing configuration differs from the bound acquisition: {case}')
    session = gate.execution_session(plan, cfg)
    expected = (plan['subject'], session, plan['ptid'], plan['epi_image_id'], plan['t1_image_id'])
    runs = cfg.get('runs', [])
    if (len(runs) != 1 or tuple(str(runs[0].get(k)) for k in
            ('subject', 'session', 'ptid', 'bold_image_id', 't1_image_id')) != expected):
        raise ValueError(f'Preprocessing case identity differs: {cfg_path}')
    eligible, intake = intake_status(case, plan, session)
    link = pair_link(folder, plan)
    evidence = dict(epi_key=plan['epi_key'], epi_image_id=plan['epi_image_id'], t1_image_id=plan['t1_image_id'],
                    subject=plan['subject'], session=session, ptid=plan['ptid'], date=plan['date'],
                    config_sha256=sha(cfg_path), intake_sha256=sha(intake), status='held')
    if not eligible:
        if link.exists() or link.is_symlink():
            raise ValueError(f'An intake-held acquisition has a published archive: {link}')
        return evidence
    target = case / 'results' / link.parent.name / link.name
    if not link.is_symlink() or link.resolve() != target or (case / 'runs' / plan['subject']).resolve() != runtime:
        raise ValueError(f'Missing or redirected fMRIPrep archive: {link}')
    meta = verify_completed_pair(case, target)
    if (meta['ptid'], meta['execution_session_label'], str(meta['epi_image_id']), str(meta['mt1_image_id']),
            meta['epi_date'], meta['mt1_date']) != (
            plan['ptid'], session, plan['epi_image_id'], plan['t1_image_id'], *gate.verified_pair_dates(plan)):
        raise ValueError(f'Published EPI/T1 identity differs: {link}')
    paths = gate.backend().paths_for(cfg, cfg['runs'][0])
    records, artifacts = {}, {}
    for stage, image in template('local_batch.seeded.example.json')['pinned_images'].items():
        record_path, record = continuation.latest(runtime, plan['subject'], stage)
        if (not continuation.completed(record) or record['config'] != cfg or record['image']['resolved'] != image
                or sha(record_path.with_name('runner_source.py')) != record['runner_sha256']):
            raise ValueError(f'Invalid {stage} execution evidence for {link}')
        continuation.check_record(record, paths, plan, runtime / 'bids', config=cfg)
        continuation.output_evidence(runtime, plan['subject'], stage)
        records[stage] = {'record': str(record_path), 'sha256': sha(record_path)}
        published = [path for path in (target / stage).rglob('*') if path.is_file()]
        files = [p for p in published if p.name != '.DS_Store' and not p.name.startswith('._')]
        sizes = [dict(files=len(paths), bytes=sum(p.stat().st_size for p in paths)) for paths in (files, published)]
        if not files or meta['output_inventory'][stage] not in sizes:
            raise ValueError(f'Published {stage} inventory differs from the completed runtime: {link}')
        for path in files:
            relative = path.relative_to(target)
            artifacts[str(relative)] = sha(path)
        if compare_runtime:
            source_root = runtime / 'derivatives'
            originals = {str(p.relative_to(source_root)): sha(p) for p in (source_root / stage).rglob('*')
                         if p.is_file() and p.name != '.DS_Store' and not p.name.startswith('._')}
            if originals != {str(p.relative_to(target)): artifacts[str(p.relative_to(target))] for p in files}:
                raise ValueError(f'Published {stage} outputs differ from the completed runtime: {link}')
    evidence.update(status='published', pair=str(link), metadata_sha256=sha(target / 'pair_metadata.json'),
                    executions=records, artifacts_sha256=artifacts)
    return evidence


def verified_handoff(folder, *, persist=True):
    """Verify every bound case before allowing XCP-D to consume the published derivatives."""
    receipt, plans = cohort_inputs(folder)
    prep_path = existing(folder / 'preprocessing.yaml')
    prep = yaml.safe_load(prep_path.read_text())
    output = folder / 'preprocessed-pairs.json'
    cases = [case_evidence(folder, receipt, plan, prep, compare_runtime=not output.exists()) for plan in plans]
    pairs = sorted(item['pair'] for item in cases if item['status'] == 'published')
    actual = sorted(str(p) for p in (folder / 'results').glob('*/*') if p.is_symlink() or p.is_dir())
    if pairs != actual:
        raise ValueError('Published archive entries differ from the bound cohort.')
    result = dict(schema=1, cohort_sha256=sha(folder / 'cohort.json'), preprocessing_sha256=sha(prep_path),
                  binding_receipt=str(receipt), binding_sha256=sha(receipt), acquisitions=cases, pairs=pairs)
    if pairs and plans[0].get('session_scheme') == 'image_ids':
        sources = [('sub-' + item['subject'], 'ses-' + item['session'], Path(item['pair']) / 'fmriprep',
                    {name.removeprefix('fmriprep/'): digest for name, digest in item['artifacts_sha256'].items()
                     if name.startswith('fmriprep/')}) for item in cases if item['status'] == 'published']
        completed_keys = {item['epi_key'] for item in cases if item['status'] == 'published'}
        raw = raw_reference(folder, [p for p in plans if p['epi_key'] in completed_keys], persist=persist)
        result['fmriprep_root'] = str(publish_derivatives(folder.parent, 'fmriprep', sources, persist=persist,
                                      dataset_links={'raw': raw, 'templateflow': prep.get('source_templateflow')}))
    if output.exists():
        if json.loads(output.read_text()) != result:
            raise ValueError(f'Preprocessing evidence changed since completion: {output}')
    elif persist:
        settings(output, result)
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


def run_case(plan, folder, receipt, prep, errors=None, *, cleanup_work=None):
    # A fresh interpreter isolates the seeded backend and the per-case environment.
    link = pair_link(folder, plan)
    ident = dict(subject=plan['ptid'], epi=plan['epi_image_id'], t1=plan['t1_image_id'],
                 session=plan['session'])
    case = case_path(folder, plan)
    command = [sys.executable, '-m', 'support.start._imaging', str(folder), str(receipt), str(prep)]
    if cleanup_work:
        command.extend(['--cleanup-work', cleanup_work])
    try:
        subprocess.run(command, input=json.dumps(plan), text=True, cwd=LAB, check=True)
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


def preview(stage, allocation):
    print(json.dumps({'stage': stage, 'resources': allocation}, indent=2, default=str), flush=True)


def preprocessing_inputs(args, prior):
    bids = None if getattr(args, 'inferred_bids', False) else args.bids
    if args.binding:
        return existing(args.binding), bids

    recorded = read_handoff(args.study, pinned=prior.get('receipt'))
    if prior:
        return existing(prior['receipt']), bids
    if recorded:
        action, root, receipt = recorded
        if action != 'bind':
            raise ValueError(f'Run Step 4A for {root} before preprocessing.')
        if bids and bids.expanduser().resolve() != root:
            raise ValueError('The requested BIDS directory does not match the active Step 4A binding.')
        return receipt, root

    # Studies prepared before the handoff record can have several reviewed revisions.
    folder = args.study / '02-bids'
    default = folder / 'binding/07.binding-receipt.json'
    candidates = list(folder.glob('*/07.binding-receipt.json'))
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
    selection = args.study / '01-selection/images/07.run-manifest.json'
    if selection.exists() and Path(record['inputs']['pairing_receipt']['path']) != selection.resolve():
        raise ValueError('Step 4A binding belongs to another selection. Review and choose the intended --binding.')
    return receipt, args.bids if receipt == default else bids


def preprocess(args, folder):
    dry_run = getattr(args, 'dry_run', False)
    prior = json.loads((folder / 'cohort.json').read_text()) if (folder / 'cohort.json').is_file() else {}
    receipt, bids = preprocessing_inputs(args, prior)
    if prior and not args.pairs:
        plans = cohort_plans(receipt, None, bids, selected_keys=prior['epi_keys'])
    else:
        plans = cohort_plans(receipt, args.pairs, bids)
    cohort = dict(receipt=str(receipt), sha256=sha(receipt), epi_keys=[p['epi_key'] for p in plans])
    if prior and prior != cohort:
        raise ValueError('Bound cohort differs from the existing preprocessing study.')
    pending = pending_preprocessing(folder, plans)
    if (folder / 'preprocessed-pairs.json').is_file() or (not pending and prior):
        verified_handoff(folder, persist=not dry_run)
        print('Preprocessing complete. No acquisitions are pending.')
        return
    config = folder / 'preprocessing.yaml'
    previous = yaml.safe_load(config.read_text()) if config.exists() else {}
    license_file = existing(args.license or previous.get('freesurfer_license') or args.study / 'license.txt')
    if not dry_run:
        ensure_docker_ready()
    batch = template('local_batch.seeded.example.json')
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
        return run_case(plan, folder, receipt, config, errors, cleanup_work=getattr(args, 'cleanup_work', None))

    run_jobs('preprocess', folder, pending, allocation, worker,
             job_path=lambda plan: case_path(folder, plan), job_storage=storage,
             profile_ok=lambda result: result is not None,
             **limits(args))
    handoff = verified_handoff(folder)
    print(f"Preprocessing complete. Published {len(handoff['pairs'])} of {len(plans)} acquisitions. "
          f"Receipt: {folder / 'preprocessed-pairs.json'}")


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
    xcpd = import_module('🔴05-postprocessing-XCP-D.code.xcpd_integrated_qc._04_01_seeded_xcpd')
    meta = xcpd.load(pair / 'pair_metadata.json')
    ready = xcpd.load(app.stage_dir(pair) / 'archive_ready.json')
    if any((pair / relative).is_symlink() for relative in ready['evidence']):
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
                or attempt.resolve() != pair.resolve() / 's10' / app.config_id / 'runs' / key / attempt.name):
            raise ValueError(f'Unexpected XCP-D attempt: {attempt}')
        record = xcpd.load(attempt / 'execution.json')
        if record.get('status') != 'success' or record.get('row') != xcpd.clean(row):
            raise ValueError(f'XCP-D execution differs from the scheduled run: {attempt}')
        work = xcpd.attempt_work(app.cfg, row, attempt)
        expected = attempt.resolve() / 'work'
        mounts = [f'{attempt.resolve()}:/job']
        if app.cfg.get('work_root'):
            if Path(app.cfg['work_root']) != app.root.parent / 'work/xcp_d':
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
            try:
                cleanup_xcpd_work(app, pair, successes, verified)
            except (OSError, ValueError, RuntimeError) as exc:
                print(f'Warning: XCP-D work cleanup incomplete for {pair.name}: {exc}', file=sys.stderr, flush=True)
        return status

    return run


def postprocess(args, folder):
    xcpd = import_module('🔴05-postprocessing-XCP-D.code.xcpd_integrated_qc._04_01_seeded_xcpd')

    dry_run = getattr(args, 'dry_run', False)
    handoff = verified_handoff(folder, persist=not dry_run)
    expected = list(map(Path, handoff['pairs']))
    if not expected:
        raise ValueError('All bound acquisitions were held by intake. No published fMRIPrep inputs for XCP-D.')
    prep = yaml.safe_load((folder / 'preprocessing.yaml').read_text())
    config = folder / 'xcpd.json'
    stored = json.loads(config.read_text()) if config.exists() else None
    cfg = template('xcpd_linc.seeded.example.json')
    cfg['random_seed'] = stored['random_seed'] if stored else prep.get('random_seed', cfg['random_seed'])
    cache = args.templateflow or (stored or {}).get('templateflow') or args.study / 'templateflow'
    tf, = writable_paths([Path(cache).expanduser()])
    license_file = Path(args.license or prep['freesurfer_license']).expanduser().resolve()
    cfg.update(root=str(folder), license=str(license_file), templateflow=str(tf), verified_case_archives=True)
    if handoff.get('fmriprep_root'):
        cfg.update(fmriprep_root=handoff['fmriprep_root'], work_root=str(args.study / 'work/xcp_d'))
    if stored is not None:
        cfg['resources'] = stored['resources']
        if cfg != stored:
            raise ValueError('XCP-D settings differ from the existing study.')
    completed = folder / 'processed-pairs.json'
    if completed.exists():
        if not stored:
            raise ValueError('Completed XCP-D receipt lacks its configuration.')
        app = xcpd.Pipeline.completed_study(config)
        verify_processed(completed, expected, app)
        print('Postprocessing complete. No acquisitions are pending.')
        return
    existing(license_file)
    if tf.exists() and not tf.is_dir():
        raise ValueError(f'XCP-D TemplateFlow path must be a directory: {tf}')
    cli = [sys.executable, LAB / '🔴05-postprocessing-XCP-D/code/xcpd_integrated_qc/_04_01_seeded_xcpd.py', '--config', config]
    cache_mounts = writable_paths([tf, folder / 'postprocessing/cache'])
    remaining = list(expected)
    mounts = [pair / 's10' for pair in remaining]
    if stored:
        config_id = cfg['run_id'] + '-' + xcpd.digest(xcpd.run_configuration(cfg, PIPELINE.resolve()))[:12]
        for snapshot in (folder / 'postprocessing').glob('*/configuration.json'):
            prior = json.loads(snapshot.read_text())
            prior_id = prior.pop('_config_id')
            if (prior == xcpd.run_configuration(cfg, prior['repo']) and prior_id != config_id
                    and prior_id == prior['run_id'] + '-' + xcpd.digest(prior)[:12]):
                raise ValueError('Unfinished XCP-D work belongs to a different checkout. '
                                 f'Resume it using the original checkout recorded in {snapshot}.')
        stage_dirs = [pair / 's10' / config_id for pair in expected]
        remaining = [sd for sd in stage_dirs if not (sd / 'archive_ready.json').is_file()]
        mounts = [sd / 'runs' for sd in remaining]
        for sd in remaining:
            for attempt in sd.glob('runs/*/attempt-*'):
                record = attempt / 'execution.json'
                if record.is_file() and json.loads(record.read_text())['status'] in ('prepared', 'running'):
                    mounts.extend([attempt, attempt / 'work', attempt / 'derivatives'])
    if not remaining:
        if dry_run:
            print('No XCP-D acquisitions are pending. The cohort receipt can be collected.')
            return
        app = xcpd.Pipeline(config)
        with (app.hub / 'worker.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            subprocess.run([*cli, 'collect'], check=True)
            verify_processed(completed, expected, app)
        return
    if not dry_run:
        ensure_docker_ready()
    allocation = allocate_stage('postprocess', folder, len(remaining), fixed_resources=stored and stored['resources'],
                                scratch=writable_paths(mounts), cache=cache_mounts, **limits(args))
    if dry_run:
        preview('postprocess', allocation)
        return
    tf.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not stored:
        cfg['resources'] = template('local_batch.seeded.example.json')['xcpd_resources']
        cfg['resources'].update(imaging_resources.tool_resources(allocation, 'mem_mb'))
    settings(config, cfg)
    app = xcpd.Pipeline(config)
    if app.pairs() != expected:
        raise ValueError('XCP-D inputs differ from the completed preprocessing cohort.')
    with (app.hub / 'worker.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        prepared = [(pair, app.prepare(pair)) for pair in expected]
        app.aggregate()
        app.scheduled_batch = True
        pending = []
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
            subprocess.run([*cli, 'preflight'], check=True)

        worker = app.run_one if errors is None else lambda row: run_xcpd_case(app, row, errors)
        if getattr(args, 'cleanup_xcpd_work', False):
            worker = xcpd_cleanup_worker(app, prepared, pending, worker)

        def execute(rows):
            return run_jobs('postprocess', folder, rows, allocation, worker,
                            job_path=app.attempt_root, job_storage=lambda row: postprocess_storage(app, row),
                            cache=cache_mounts,
                            profile_ok=lambda row: row == 'success', **limits(args))
        pilot = app.hub / 'pilot_success.json'
        while pending and not pilot.exists():
            row = pending.pop(0)
            execute([row])
            if not pilot.exists():
                _, rec = app.latest(row)
                if not rec or rec['status'] != 'skipped_insufficient_time':
                    raise ValueError(f'XCP-D pilot awaits validation. See {app.hub / "events.jsonl"}')
        if pending:
            execute(pending)
        for pair, rows in prepared:
            if not (app.stage_dir(pair) / 'archive_ready.json').exists() and not app.mark_ready(pair, rows):
                raise ValueError(f'XCP-D or QC is incomplete: {pair}. See {app.hub / "events.jsonl"}')
        subprocess.run([*cli, 'collect'], check=True)
        verify_processed(completed, expected, app)
    print(f'Open the reports listed in {app.hub / "visual_review.tsv"}')


def verified_xcpd_rows(app, pair):
    xcpd = import_module('🔴05-postprocessing-XCP-D.code.xcpd_integrated_qc._04_01_seeded_xcpd')

    ready = json.loads(existing(app.stage_dir(pair) / 'archive_ready.json').read_text())
    if (ready.get('status') != 'postprocessing_complete_final_QC_pending'
            or ready.get('config_id') != app.config_id or not ready.get('runs') or not ready.get('evidence')
            or ready.get('subject') != json.loads((pair / 'pair_metadata.json').read_text())['subject']):
        raise ValueError(f'XCP-D or QC is incomplete: {pair}')
    for relative, expected in ready['evidence'].items():
        if Path(relative).is_absolute() or '..' in Path(relative).parts or sha(pair / relative) != expected:
            raise ValueError(f'XCP-D completion evidence changed: {pair / relative}')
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


def verify_processed(output, pairs, app):
    sources = []
    for pair in pairs:
        for row in verified_xcpd_rows(app, pair):
            if row.get('xcpd_status') == 'success' and app.cfg.get('fmriprep_root'):
                attempt = Path(row['xcpd_attempt'])
                sources.append((row['sub'], row['ses'], attempt / 'derivatives',
                                json.loads((attempt / 'output_manifest.json').read_text())))
    receipt = dict(config_id=app.config_id, pairs=list(map(str, pairs)))
    if sources:
        publish_derivatives(output.parent.parent, 'xcp_d', sources, dataset_links={
            'preprocessed': app.cfg['fmriprep_root'], 'templateflow': app.cfg['templateflow']})
    elif app.cfg.get('fmriprep_root'):
        target = output.parent.parent / 'derivatives/xcp_d'
        if target.exists() or target.is_symlink() or (output.parent / 'xcp_d-publication.json').exists():
            raise ValueError('An XCP-D derivative dataset exists without successful runs.')
        print('All XCP-D runs were skipped by QC. No derivative dataset was published.')
    if output.is_file():
        if json.loads(output.read_text()) != receipt:
            raise ValueError('Published inputs differ from the completed XCP-D cohort.')
    else:
        settings(output, receipt)


def run_images(args, folder):
    preprocess(args, folder)
    if not getattr(args, 'dry_run', False) or (folder / 'preprocessed-pairs.json').is_file():
        if getattr(args, 'errors', None) is not None:
            args.errors.stage = '05-postprocessing'
        postprocess(args, folder)


def qc_pairs(folder, app):
    from support.pipeline._session_mapping import mapped_pair, session_index

    pairs = list(app.pairs())
    processed = json.loads(existing(folder / 'processed-pairs.json').read_text())
    if processed != dict(config_id=app.config_id, pairs=list(map(str, pairs))):
        raise ValueError('Published cohort differs from the completed run.')
    mapping = session_index(folder.parent, (pair.name for pair in pairs))
    identities = {}
    for pair in pairs:
        meta = app.verify_complete_pair(pair)
        mapped_pair(mapping, meta)
        identities[pair] = 'sub-' + meta['subject'], 'ses-' + meta['execution_session_label']
    return identities


def review_inputs(folder, xcpd):
    if (folder.parent / 'metadata/archive-merge.json').exists():
        from support.workflow._archive_review import open_review
        return open_review(folder, xcpd)
    app = xcpd.Pipeline.completed_study(existing(folder / 'xcpd.json'))
    return app, qc_pairs(folder, app), None


def cohort_iqms(args, folder):
    """Build the two wide metric tables used by the native seeded R fitter."""
    xcpd = import_module('🔴05-postprocessing-XCP-D.code.xcpd_integrated_qc._04_01_seeded_xcpd')
    xcpd.inspect_protocol(LAB)
    app, identities, _ = review_inputs(folder, xcpd)
    cfg = {}
    for modality, modality_dir, metrics in [
            ('bold', 'func', 'aor aqi efc fd_mean dvars_std fwhm_avg snr tsnr'),
            ('T1w', 'anat', 'cjv efc fwhm_avg cnr snr_total tpm_overlap_csf tpm_overlap_gm tpm_overlap_wm')]:
        suffix = '_T1w' if modality == 'T1w' else ''
        fields = {m: m + suffix for m in metrics.split()}
        stream = StringIO()
        writer = csv.DictWriter(stream, fieldnames=['participant_id', 'ses_id', *fields.values()], delimiter='\t',
                                lineterminator='\n')
        writer.writeheader()
        for pair, (sub, ses) in identities.items():
            base = pair / 'mriqc' / sub / ses / modality_dir
            files = list(base.glob(f'{sub}_{ses}_*{modality}.json'))
            if len(files) != 1:
                raise ValueError(f'Expected one {modality} IQM file in {base}.')
            iqms = json.loads(files[0].read_text())
            writer.writerow(dict(participant_id=sub, ses_id=ses, **{name: iqms.get(m) for m, name in fields.items()}))
        cfg['group_' + modality.lower() + '_tsv'] = str(fixed_text(folder / f'iqms-{modality}.tsv', stream.getvalue()))
    config = settings(folder / 'iqms.json', dict(mriqc=cfg))
    target = folder / 'cohort-iqms'
    subprocess.run([sys.executable, LAB / 'support/workflow/_00_19_iqm_seeded.py', '--config', config,
                    '--out-dir', target, '--execute'], check=True)
    print(f'Review the cohort flags in {existing(target / "all_IQMs_with_QC_flags_clean.tsv")}')


def phase_checks(folder, identities):
    """Read the original Step 4A binding for the published subset of the Step 4B cohort."""
    EVIDENCE = import_module('🔴03-bids.code._02_03_convert_dicom').EVIDENCE
    compare_directions = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code._02_27_restore_phase_encoding').compare_directions

    if not (folder / 'cohort.json').is_file():
        return None  # Independent historical archives have no bound BIDS inputs.
    receipt, plans = cohort_inputs(folder)
    if all(p.get('session_scheme') != 'image_ids' for p in plans):
        return None  # Historical execution labels can differ from their source session names.
    wanted = set(identities.values())
    plans = [p for p in plans if ('sub-' + p['subject'], 'ses-' + p['session']) in wanted]
    if len(plans) != len(wanted):
        raise ValueError('Published sessions differ from the bound phase QC cohort.')
    inputs = binding.proof_files(receipt)['inputs']
    proof = binding.proof_files(inputs['pairing_receipt']['path'])
    repairs = {}
    for name, source in inputs.items():
        if name.startswith('conversion_') and name.removeprefix('conversion_').isdigit():
            path = Path(source['path'])
            root = str(path.parents[len(EVIDENCE.parts)])
            data = binding.read_json(path)
        elif name.startswith('preparation_') and name.removeprefix('preparation_').isdigit():
            data = binding.read_json(source['path'])
            root = data['bids_root']
        else:
            continue
        phase = data.get('phase_encoding') or {}
        for iid, repair in phase.get('repairs', {}).items():
            repairs[root, iid] = repair
    return compare_directions(plans, proof, repairs)


def review_cohort(app, flags, pointer, *, preview, allow_pending, checks, errors):
    """Use the final QC rules in a private staging area before publishing a decision."""
    xcpd = import_module('🔴05-postprocessing-XCP-D.code.xcpd_integrated_qc._04_01_seeded_xcpd')

    with (app.hub / 'aggregation.lock').open('a') as lock, TemporaryDirectory(dir=app.hub, prefix='.review-') as temp:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if pointer.exists() or pointer.is_symlink():
            raise ValueError(f'A finalization is already recorded in {pointer}. Use clinical to continue.')
        # Keep the real cohort and attempt paths. Only the aggregation output
        # directory changes, so preview and finalize share every QC decision.
        staged = copy(app)
        staged.hub = Path(temp)
        visual = app.hub / 'visual_review.tsv'
        edited = staged.hub / visual.name
        if visual.exists():
            shutil.copyfile(visual, edited)
        original = sha(edited) if edited.exists() else None
        flags_hash = sha(flags)
        rows = staged.aggregate(cohort_ready=True, mriqc_flags=str(flags), phase_checks=checks)
        if not rows:
            raise ValueError('No completed runs available for cohort review.')
        if sha(flags) != flags_hash or (sha(visual) if visual.exists() else None) != original:
            raise ValueError('Review inputs changed during aggregation. Repeat preview.')
        if original:
            history = app.hub / 'manual_review_history' / (original + '.tsv')
            history.parent.mkdir(exist_ok=True)
            if not history.exists():
                os.link(staged.hub / 'manual_review_history' / history.name, history)
            if sha(history) != original:
                raise ValueError(f'Cannot verify the archived visual review in {history}.')
        review_hash = sha(edited)
        if original != review_hash:
            edited.replace(visual)
        report = app.hub / 'review-preview.tsv'
        columns = [*xcpd.KEYS, 'ptid', 'epi_image_id', 'mt1_image_id',
                   'review_reason', 'euler_qc_status', 'euler_qc_reason', 'euler_reference_subjects',
                   'mriqc_flag_status', 'mriqc_exclude_flag', *xcpd.PHASE_FIELDS,
                   'phase_review_status', 'phase_review_reason',
                   'visual_qc_status', 'euler_visual_qc_status', 'provisional_status', 'reason']
        xcpd.tsv(report, [dict(r, provisional_status=r['final_qc_status'], reason=r['final_exclusion_reason'])
                          for r in rows], columns)
        for row in rows:
            if row['phase_qc_status'] == 'mismatch':
                errors.add(f"{row['phase_qc_reason']} Phase review: {row['phase_review_status']}.",
                           status='Held' if row['phase_review_status'] == 'pending' else 'Reviewed',
                           subject=row['ptid'], epi=row['epi_image_id'], t1=row['mt1_image_id'],
                           session=row['ses'], evidence=report)
        pending = sum(r['final_qc_status'] == 'pending_review' for r in rows)
        print(f'Pending reviews: {pending}/{len(rows)}. Review {report}.')
        if preview or (pending and not allow_pending):
            print(f'Record any required visual and phase decisions in {visual}.')
        if preview:
            return
        if pending and not allow_pending:
            raise ValueError('Complete pending reviews and repeat preview, or use --allow-pending '
                             'to keep pending runs out of clinical eligibility.')
        result, = (staged.hub / 'finalizations').iterdir()
        destination = app.hub / 'finalizations' / result.name
        destination.parent.mkdir(exist_ok=True)
        if destination.exists():
            raise ValueError(f'Finalization already exists at {destination}.')
        if sha(visual) != review_hash or sha(flags) != flags_hash:
            raise ValueError('Review inputs changed before finalization. Repeat preview.')
        result.rename(destination)
        master = destination / 'final_qc_master.tsv'
        settings(pointer, dict(final_qc=str(master), sha256=sha(master), pending_reviews=pending,
                               allow_pending=allow_pending, mriqc_flags_sha256=flags_hash, review_sha256=review_hash))
        print(f'Final imaging decisions: {master}')


def finalize(args, folder):
    preview = args.action == 'preview'
    if not preview and not args.cohort_complete:
        raise ValueError('Finish cohort and visual review, then add --cohort-complete.')
    flags = existing(args.mriqc_flags or folder / 'cohort-iqms/all_IQMs_with_QC_flags_clean.tsv')
    xcpd = import_module('🔴05-postprocessing-XCP-D.code.xcpd_integrated_qc._04_01_seeded_xcpd')
    xcpd.inspect_protocol(LAB)
    app, identities, checks = review_inputs(folder, xcpd)
    review_cohort(app, flags, folder / 'finalization.json', preview=preview, allow_pending=args.allow_pending,
                  checks=checks if checks is not None else phase_checks(folder, identities), errors=args.errors)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('receipt', type=Path)
    parser.add_argument('config', type=Path)
    parser.add_argument('--cleanup-work', nargs='?', const='all', choices=('fmriprep', 'all'))
    args = parser.parse_args()
    publish_case(json.load(sys.stdin), args.folder, args.receipt, args.config, cleanup_work=args.cleanup_work)
