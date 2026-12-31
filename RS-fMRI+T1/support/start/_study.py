"""Shared file layout and command handling for the numbered study commands."""
import sys
from pathlib import Path
import argparse
from contextlib import contextmanager
import fcntl
import json
import os
import subprocess
import tempfile
from typing import NamedTuple

from ._error_log import StudyErrors
from ._step_paths import (
    CURRENT, PREVIOUS_ROOTS, STEP_DEFAULTS, processing_path, register_processing, register_step, step_path,
    _legacy, selected_data,
)

LAB = Path(__file__).resolve().parents[2]
PIPELINE = LAB / 'support/pipeline'
STEP2_DIR = STEP_DEFAULTS['Step02']
STEP3_DIR = STEP_DEFAULTS['Step03']
# Recognize earlier study folders when locating existing inputs.
STEP2_DIRS = (STEP2_DIR, 'Step02', 'Step2_dcm to nifti')
STEP3_DIRS = (STEP3_DIR, 'Step03', 'Step3_bids')


def parser(description, actions=(), *, step=None):
    cli = argparse.ArgumentParser(description=description)
    cli.add_argument('study', metavar='ADNI_WORK_DIR_OR_BIDS',
                     help=f'Study folder, its {STEP2_DIR} input or its {STEP3_DIR} dataset')
    if step:
        cli.set_defaults(step=step)
        cli.add_argument('--step-dir', type=Path,
                         help=f'Folder directly inside the study (default: recorded folder or {STEP_DEFAULTS[step]})')
    if actions:
        cli.add_argument('action', choices=actions)
    return cli


def study_bids(study):
    """Use a single BIDS dataset, including one with a custom Step 3 folder name."""
    candidates = [path for path in study.iterdir() if not path.name.startswith('.')
                  and (any(path.glob('sub-*/sub-*_mapping.json'))
                       or ((path / 'dataset_description.json').is_file()
                           and (path.name in (*STEP3_DIRS, 'bids')
                                or (path / 'sourcedata/conversion/conversion.json').is_file())))]
    if len(candidates) > 1:
        raise ValueError('Multiple BIDS datasets found. Choose one with --bids.')
    if candidates:
        return candidates[0]
    for dataset in (study / 'bids', study / '02-bids/rawdata'):
        if dataset.exists() or dataset.is_symlink():
            return dataset
    return None


def bids_state_dir(study, *, output=None):
    """Locate historical handoffs for read-only compatibility."""
    metadata = _legacy(study).metadata
    if (any((study / name).is_dir() for name in STEP2_DIRS)
            or any((study / name / 'dataset_description.json').is_file() for name in STEP3_DIRS)
            or (metadata / 'current.json').is_file()):
        return metadata
    if output is not None and output.parent == study and output.name not in ('nifti_from_dicom', 'bids'):
        return metadata
    return study / '02-bids'


class Handoff(NamedTuple):
    action: str
    root: Path
    receipt: Path


def handoff_path(study, *, output=None):
    path = bids_state_dir(study, output=output) / 'current.json'
    if path.resolve() != path:
        raise ValueError(f'Redirected study record: {path}')
    return path


def read_handoff(study, *, pinned=None):
    """Read existing study records from earlier releases only."""
    from support.pipeline._shared import sha
    path = handoff_path(study)
    if not path.exists():
        return None
    record = json.loads(path.read_text())
    if (not isinstance(record, dict) or record.get('study') != str(study)
            or record.get('action') not in ('convert', 'bind')
            or not all(isinstance(record.get(k), str) for k in ('root', 'receipt', 'sha256'))):
        raise ValueError(f'Invalid record for this study: {path}')
    if pinned and record['receipt'] != pinned:
        return None  # A later conversion cannot redirect a running cohort.
    root, receipt = Path(record['root']), Path(record['receipt'])
    if (root.resolve() != root or existing(receipt) != receipt or sha(receipt) != record['sha256']):
        raise ValueError(f'Study output changed since {record["action"]}: {receipt}')
    if record['action'] != 'bind' and receipt != root / 'sourcedata/conversion/conversion.json':
        raise ValueError(f'Conversion record does not match the study output: {path}')
    if 'managed' in record and (not isinstance(record['managed'], str) or Path(record['managed']).resolve() != root):
        raise ValueError('The managed BIDS directory does not match the verified pairs.')
    return Handoff(record['action'], root, receipt)


def use_managed_bids(args, study, dataset):
    stage = dataset.parent
    if stage.resolve() != stage or (stage.exists() and not stage.is_dir()):
        raise ValueError('Use a local 02-bids study directory. Its rawdata folder may link to an external dataset.')
    action = getattr(args, 'action', None)
    if action == 'nifti':
        return  # This step only needs the study root, even before a BIDS dataset exists.
    linked = dataset.is_symlink()
    if action == 'convert' and (linked or dataset.exists()):
        raise ValueError('Conversion requires a new BIDS destination. Run Step 4A for an existing dataset.')
    planned = action in (None, 'convert') and not linked and not dataset.exists()
    if (not planned and not (dataset / 'dataset_description.json').is_file()
            and not any(dataset.glob('sub-*/sub-*_mapping.json'))):
        raise ValueError(f'Missing BIDS dataset_description.json: {dataset}')
    dataset = dataset.resolve()
    if action in ('bind', 'convert', 'preprocess', 'run'):
        if args.bids is not None and args.bids.expanduser().resolve() != dataset:
            raise ValueError('The positional BIDS path and --bids specify different datasets.')
        args.bids = dataset
    elif action and (processing_path(study, 'Step04B') / 'cohort.json').is_file():
        from ._imaging import check_bids_root, cohort_inputs
        _, plans = cohort_inputs(processing_path(study, 'Step04B'))
        check_bids_root(plans, dataset)


def locate_study(args):
    if not args.study.strip():
        raise ValueError('Enter the study folder or its BIDS path.')
    path = Path(args.study).expanduser()
    if path.name in STEP2_DIRS:
        if path.is_symlink() or not path.is_dir():
            raise ValueError(f'Missing or redirected Step 2 folder: {path}')
        if getattr(args, 'action', None) == 'convert':
            if args.nifti_dir and args.nifti_dir.expanduser().resolve() != path.resolve():
                raise ValueError('The two Step 2 input paths disagree.')
            args.nifti_dir = path.resolve()
        path = path.resolve().parent
    study_markers = (*CURRENT, *PREVIOUS_ROOTS, 'Step01', STEP_DEFAULTS['Step01'],
                     '01-selection', '02-bids', '03-imaging', 'bids',
                     *STEP2_DIRS, *STEP3_DIRS)
    marked_study = any((path / marker).is_dir() for marker in study_markers)
    legacy = path.parts[-2:] == ('02-bids', 'rawdata')
    named_dataset = legacy or path.name in ('bids', *STEP3_DIRS)
    managed = named_dataset and (not marked_study or (path / 'dataset_description.json').is_file())
    if managed:
        dataset_name = '02-bids/rawdata' if legacy else path.name
        path = path.parent.parent if legacy else path.parent
    root = path.resolve()
    if not root.is_dir() or root.is_relative_to(LAB.parent) or LAB.parent.is_relative_to(root):
        raise ValueError('Choose an existing ADNI work directory outside the code repository.')
    raw_layout = (not managed and not marked_study
                  and (root.name.casefold() == 'rawdata' or any(p.is_dir() for p in root.glob('sub-*'))))
    if raw_layout or any((p / 'dataset_description.json').is_file() for p in (root, *root.parents)):
        raise ValueError(f'Use the study folder, its {STEP3_DIR} or bids directory or its earlier 02-bids/rawdata path. '
                         'For external BIDS, pass the study folder and use --bids for binding or preprocessing.')
    if managed:
        use_managed_bids(args, root, root / dataset_name)
    elif (getattr(args, 'action', None) in ('run', 'preprocess') and args.bids is None
          and not getattr(args, 'binding', None)):
        args.bids = study_bids(root)
        args.inferred_bids = True
    return root


def run(cli, entry, *, args=None, stage=None):
    if args is None:
        args = cli.parse_args()
    try:
        args.study = locate_study(args)
    except (ValueError, KeyError, OSError, RuntimeError) as exc:
        cli.error(str(exc))
    action = getattr(args, 'action', None) or 'select'
    destination = getattr(args, 'step_dir', None)
    if action in ('nifti', 'convert'):
        destination = getattr(args, 'nifti_dir' if action == 'nifti' else 'bids', None)
    elif getattr(args, 'step', None):
        try:
            destination = step_path(args.study, args.step, destination)
            if destination.name in ('03-imaging', '02-bids', 'metadata', 'shared-metadata'):
                # A historical combined output has no single stage owner.
                destination = None
        except ValueError as exc:
            cli.exit(1, f'Stopped: {exc}\n')
    args.errors = StudyErrors(args.study, stage or cli.prog, action, destination=destination)
    failure = None
    try:
        entry(args)
    except Exception as exc:
        failure = exc
        args.errors.add(f'{type(exc).__name__}: {exc}', subject=getattr(args, 'error_subject', ''))
    try:
        if not getattr(args, 'dry_run', False):
            args.errors.save()
    except Exception as exc:
        print(f'Error saving {args.errors.path}: {exc}', file=sys.stderr)
        if failure is None:
            cli.exit(1)
    if isinstance(failure, (ValueError, KeyError, OSError, RuntimeError, subprocess.CalledProcessError)):
        cli.exit(1, f'Stopped: {failure}\n')
    if failure is not None:
        raise failure


@contextmanager
def stage_folder(study, name):
    folder = study / name
    if folder.is_symlink() or (folder / '.running.lock').is_symlink():
        raise ValueError(f'Redirected study path: {folder}')
    folder.mkdir(mode=0o700, exist_ok=True)
    with (folder / '.running.lock').open('a') as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError(f'Another command is running in {folder}') from exc
        yield folder


@contextmanager
def step_folder(args):
    if getattr(args, 'dry_run', False):
        yield step_path(args.study, args.step, args.step_dir)
        return
    target = register_step(args.study, args.step, args.step_dir)
    with stage_folder(args.study, target.name) as folder:
        yield folder


@contextmanager
def processing_folder(args, *, track_subject=True):
    """Lock only this participant’s private execution directory."""
    if getattr(args, 'dry_run', False):
        yield processing_path(args.study, args.step, args.step_dir)
        return
    target = register_processing(args.study, args.step, args.step_dir)
    with stage_folder(target.parent, target.name) as folder:
        try:
            yield folder
        except Exception:
            if track_subject and folder.parent.name == '.execution':
                args.error_subject = folder.parents[1].name
            raise


def fixed_text(path, content):
    """Install an entire settings file once. A retry must supply the same content."""
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(content)
            f.flush()
            try:
                os.link(temp, path)
            except FileExistsError:
                if path.read_text() != content:
                    raise ValueError(f'Inputs differ from {path}. Use a fresh output or study folder.')
        finally:
            temp.unlink()
    return path


def settings(path, values):
    return fixed_text(path, json.dumps(values, indent=2, sort_keys=True, default=str) + '\n')


def template(name):
    templates = {
        'local_batch.seeded.example.json': '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/config',
        'xcpd_linc.seeded.example.json': '🔴05-postprocessing-XCP-D/code/config',
    }
    return json.loads((LAB / templates[name] / name).read_text())


def existing(path):
    path = Path(path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f'Missing input file: {path}')
    return path


def selection_receipt(study, override=None):
    from support.pipeline._shared import proof_files
    path = existing(override or selected_data(study) / '07.run-manifest.json')
    return path, proof_files(path)


def finalized_master(study, override=None):
    from support.pipeline._shared import sha
    if override:
        path = existing(override)
    else:
        receipt = json.loads(existing(step_path(study, 'Step07') / 'finalization.json').read_text())
        path = existing(receipt['final_qc'])
        if sha(path) != receipt['sha256']:
            raise ValueError(f'Final QC master changed: {path}')
    summary = json.loads(existing(path.with_name('summary.json')).read_text())
    if (path.name != 'final_qc_master.tsv'
            or summary.get('cohort_finalization_deferred') is not False):
        raise ValueError('Choose a cohort-finalized final_qc_master.tsv.')
    return path
