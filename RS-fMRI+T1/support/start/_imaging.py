"""Resource options, Docker readiness and read-only study records."""
import json
from pathlib import Path
import os
import platform
import shutil
import subprocess
import sys
import time

from ._step_paths import processing_study, step_path
from ._study import bids_state_dir, existing
from support.pipeline._shared import read, read_json, resident_sha, sha


def resource_options(cli):
    cli.add_argument('--license', type=Path, help='FreeSurfer license file')
    cli.add_argument('--max-cpus', type=int, help='CPU budget ceiling')
    cli.add_argument('--max-memory-gib', type=int, help='Memory budget ceiling in GiB')
    cli.add_argument('--dry-run', action='store_true', help='Preview resources without starting jobs')
    concurrency = cli.add_mutually_exclusive_group()
    concurrency.add_argument('--max-jobs', type=int, help='Cap automatic concurrency')
    return concurrency


def preparation_receipt(study, bids):
    """Resolve a single Step 4A receipt for a new run, including older study layouts."""
    from support.pipeline._bound_plans import NAMES

    root = str(bids.resolve())
    matches = []
    found = False
    parents = {step_path(study, 'Step04A'), bids_state_dir(study), study / '02-bids'}
    folders = {path for parent in parents for path in parent.glob('binding*')
               if path.name == 'binding' or path.name.removeprefix('binding-').isdecimal()}
    # A custom preparation may have written settings but no receipt yet.
    for parent in parents | {study}:
        folders.update(path.parent for path in parent.glob('*/' + NAMES['receipt']))
        for config in parent.glob('*/settings.json'):
            if config.parent in folders or config.resolve() != config or not config.is_file():
                continue
            candidate = read_json(config)
            if isinstance(candidate, dict) and candidate.get('step4a'):
                folders.add(config.parent)
    for folder in sorted(folders):
        config = folder / 'settings.json'
        receipt = folder / NAMES['receipt']
        if folder.resolve() != folder or config.is_symlink() or receipt.is_symlink():
            raise ValueError(f'Redirected Step 4A record: {folder}')
        if not config.is_file():
            raise ValueError(f'Incomplete Step 4A preparation. Missing settings: {config}')
        settings = read_json(config)
        if not isinstance(settings, dict) or settings.get('step4a') is not True:
            raise ValueError(f'Invalid Step 4A settings: {config}')
        found = True
        if settings.get('bids_roots') != [root]:
            continue
        if not receipt.is_file():
            raise ValueError(f'Incomplete Step 4A preparation: {receipt}')
        if read_json(receipt)['inputs']['config']['path'] != str(config):
            raise ValueError(f'Step 4A receipt does not match its settings: {receipt}')
        matches.append(receipt)
    if len(matches) > 1:
        raise ValueError('Multiple Step 4A receipts match this dataset. Specify --binding.')
    if found and not matches:
        raise ValueError(f'No Step 4A receipt matches {root}. Check --bids or specify --binding.')
    return matches[0] if matches else None


def check_bids_root(plans, bids):
    root = bids.expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f'Missing BIDS directory: {root}')
    verified_roots = {Path(plan[scan]['BIDS_ROOT']).resolve() for plan in plans for scan in ('epi', 't1')}
    if verified_roots != {root}:
        raise ValueError(f'BIDS directory does not match the verified pairs: {root}. '
                         'Use the matching Step 4A receipt with --binding.')
    # Each isolated tool run receives its own description when staging the verified pair.
    if not (root / 'dataset_description.json').is_file() and not all(
            (root / f"sub-{plan['subject']}" / f"sub-{plan['subject']}_mapping.json").is_file()
            for plan in plans):
        raise ValueError(f'Missing BIDS dataset_description.json: {root}')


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


def writable_paths(paths):
    """Resolve existing redirects before probing an acquisition's writable mounts."""
    result = []
    for path in paths:
        for component in (path, *path.parents):
            if component.is_symlink() and not component.exists():
                raise ValueError(f'Writable mount is unavailable: {component}')
        result.append(path.resolve())
    return list(dict.fromkeys(result))


def intake_status(case, plan, session):
    path = case / 'pair/processing/results/step5/intake_decisions.tsv'
    rows = read(path, ('sub', 'ses', 'strict_upstream_eligible'))
    if len(rows) != 1 or (rows[0]['sub'], rows[0]['ses']) != ('sub-' + plan['subject'], 'ses-' + session):
        raise ValueError(f'Intake identity mismatch: {path}')
    eligible = rows[0].get('preprocessing_eligible', rows[0]['strict_upstream_eligible']).lower()
    if eligible not in ('true', 'false'):
        raise ValueError(f'Invalid intake decision: {path}')
    return eligible == 'true', path


def cohort_inputs(folder):
    from support.pipeline import _preprocessing_inputs as inputs

    cohort = json.loads(existing(folder / 'cohort.json').read_text())
    receipt = existing(cohort['receipt'])
    if sha(receipt) != cohort['sha256']:
        raise ValueError('Preprocessing binding receipt changed.')
    proof = read_json(receipt)
    if proof.get('version') == inputs.VERSION:
        _, plans = inputs.verified_plans(receipt)
        if [plan['epi_key'] for plan in plans] != cohort['epi_keys']:
            raise ValueError('Preprocessing cohort differs from the Step 3 input list.')
        return receipt, plans
    for name, item in proof.get('inputs', {}).items():
        if name.startswith(('original_json_', 'prepared_json_', 'step2_json_', 'archived_json_', 'dicom_', 'preparation_')):
            path = Path(item['path'])
            if path.resolve() != path or resident_sha(path) != item['sha256']:
                raise ValueError(f'Step 4A metadata evidence changed: {path}')
    plans_file = proof['outputs']['plans']
    if sha(plans_file['path']) != plans_file['sha256']:
        raise ValueError('Bound acquisition plans changed.')
    plans = {plan['epi_key']: plan for plan in read_json(plans_file['path'])}
    keys = cohort['epi_keys']
    if not keys or len(set(keys)) != len(keys) or not set(keys) <= plans.keys():
        raise ValueError('Preprocessing cohort contains unknown or duplicate acquisitions.')
    return receipt, [plans[key] for key in keys]


def preview(stage, allocation):
    print(json.dumps({'stage': stage, 'resources': allocation}, indent=2, default=str), flush=True)


def qc_pairs(folder, app):
    from support.pipeline._session_mapping import mapped_pair, session_index

    pairs = list(app.pairs())
    processed = json.loads(existing(folder / 'processed-pairs.json').read_text())
    if processed != dict(config_id=app.config_id, pairs=list(map(str, pairs))):
        raise ValueError('Published cohort differs from the completed run.')
    mapping = session_index(processing_study(folder), (pair.name for pair in pairs))
    identities = {}
    for pair in pairs:
        meta = app.verify_complete_pair(pair)
        mapped_pair(mapping, meta)
        identities[pair] = 'sub-' + meta['subject'], 'ses-' + meta['execution_session_label']
    return identities


def phase_checks(folder, identities):
    """Read the original Step 4A binding for the published subset of the Step 4B cohort."""
    from support.pipeline._scan_contract import EVIDENCE
    from support.pipeline import _bound_plans as binding
    from support.pipeline import _preprocessing_inputs as preprocessing
    from support.pipeline._phase_evidence import compare_directions

    if not (folder / 'cohort.json').is_file():
        return None  # Independent historical archives have no bound BIDS inputs.
    receipt, plans = cohort_inputs(folder)
    if all(p.get('session_scheme') != 'image_ids' for p in plans):
        return None  # Historical execution labels can differ from their source session names.
    wanted = set(identities.values())
    plans = [p for p in plans if ('sub-' + p['subject'], 'ses-' + p['session']) in wanted]
    if len(plans) != len(wanted):
        raise ValueError('Published sessions differ from the bound phase QC cohort.')
    record = read_json(receipt)
    if record.get('version') == preprocessing.VERSION:
        return compare_directions(plans, record, {})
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
