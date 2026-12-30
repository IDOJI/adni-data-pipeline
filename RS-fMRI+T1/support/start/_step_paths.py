"""Choose one local output directory per numbered study step."""
from contextlib import contextmanager, nullcontext
import json
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from typing import NamedTuple

from support.pipeline._scan_contract import PARTICIPANT


class StudyFolders(NamedTuple):
    collections: Path
    dicom: Path
    tables: Path
    metadata: Path
    review: Path


CURRENT = ('01-collections', '02-sourcedata', 'shared-clindata', 'shared-metadata', 'shared-review')
PREVIOUS = ('collections', 'LONI_download/sourcedata', 'LONI_download/clindata', 'metadata', 'review')
PREVIOUS_ROOTS = ('collections', 'LONI_download', 'metadata', 'review')


def study_folders(study):
    """Resolve the whole study together, including partial setups and read-only previews."""
    def present(names):
        return [path for path in (study / name for name in names) if path.exists() or path.is_symlink()]

    current = present(CURRENT)
    previous = present(PREVIOUS_ROOTS)
    # Standalone run history does not contain a previous study's inputs or registry.
    history = study / 'metadata'
    if (current and previous == [history] and not history.is_symlink() and history.is_dir()
            and (history / 'runs').is_dir() and not (history / 'runs').is_symlink()
            and all(item.name == 'runs' for item in history.iterdir())):
        previous = []
    if current and previous:
        raise ValueError(f'Mixed study layouts: {current[0]} and {previous[0]}. Use one layout per study.')
    folders = StudyFolders(*(study / name for name in (PREVIOUS if previous else CURRENT)))
    for path in (study / 'LONI_download', *folders):
        if path.is_symlink() or (path.exists() and not path.is_dir()):
            raise ValueError(f'Invalid or redirected study folder: {path}')
    return folders

# Keep the keys in step-folders.json stable across changes to the display names.
STEP_DEFAULTS = {
    'Step00': 'Step00_installation',
    'Step01': 'Step01_selection',
    'Step02': 'Step02_dicom-to-nifti',
    'Step03': 'Step03_BIDS',
    'Step04A': 'Step04A_preparation',
    'Step04B': 'Step04B_preprocessing-fMRIPrep',
    'Step05': 'Step05_postprocessing-XCP-D',
    'Step06': 'Step06_archive-merge',
    'Step07': 'Step07_quality-control',
    'Step08': 'Step08_export',
    'Step09': 'Step09_harmonization',
}
STEPS = ('Step00', 'Step01', 'Step04A', 'Step04B', 'Step05', 'Step06', 'Step07', 'Step08', 'Step09')
PROCESSING_STEPS = ('Step04B', 'Step05')
RESERVED = {*CURRENT, *PREVIOUS_ROOTS, 'work', 'templateflow',
            'derivatives', 'bids', 'nifti_from_dicom', 'original', 'archive-records',
            '01-selection', '02-bids', '03-imaging', '04-harmonization',
            'Step2_dcm to nifti', 'Step3_bids'}


def _reserved_for_other_steps(step):
    names = RESERVED.copy()
    for key, default in STEP_DEFAULTS.items():
        if key != step:
            names.update((key, default))
    return names


def default_folder(study, step):
    """Prefer an existing numbered folder and never choose between two outputs."""
    current = study / STEP_DEFAULTS[step]
    previous = study / step
    if not (previous.exists() or previous.is_symlink()):
        return current
    if current.exists() or current.is_symlink():
        option = {'Step02': 'NIFTI_DIR', 'Step03': '--bids'}.get(step, '--step-dir')
        raise ValueError(f'Multiple folders for {step}. Specify {option}.')
    return previous


def _validate(study, step, name):
    if (step not in STEPS or not isinstance(name, str) or not name.strip() or name.startswith('.')
            or '/' in name or '\\' in name or any(ord(c) < 32 for c in name)
            or name.casefold() in {n.casefold() for n in _reserved_for_other_steps(step)}):
        raise ValueError(f'Choose a distinct folder name directly inside the study for {step}.')
    path = study / name
    if path.is_symlink() or (path.exists() and not path.is_dir()):
        raise ValueError(f'Missing or redirected step directory: {path}')
    return path


def _folders(study):
    record = study_folders(study).metadata / 'step-folders.json'
    if record.is_symlink() or record.parent.is_symlink():
        raise ValueError(f'Redirected step directory record: {record}')
    saved = json.loads(record.read_text()) if record.exists() else {}
    if not isinstance(saved, dict):
        raise ValueError(f'Invalid step directory record: {record}')
    names = set()
    for key, name in saved.items():
        _validate(study, key, name)
        if name.casefold() in names:
            raise ValueError(f'Duplicate step directory: {name}')
        names.add(name.casefold())
    return record, saved


def check_conversion_output(study, step, path):
    """Keep revisable Step 2 and 3 destinations separate from other study outputs."""
    if path.is_symlink():
        raise ValueError(f'Use an output folder without symbolic links: {path}')
    root = path.resolve()
    if not root.is_relative_to(study) or root == study:
        return  # Standalone exports and input overlaps are checked by the converter.
    name = root.relative_to(study).parts[0]
    allowed = {'Step02': {'Step2_dcm to nifti', 'nifti_from_dicom'},
               'Step03': {'Step3_bids', 'bids'}}[step]
    if step == 'Step03' and root == study / '02-bids/rawdata':
        return
    _, saved = _folders(study)
    occupied = (_reserved_for_other_steps(step) - allowed) | set(saved.values())
    if name.casefold() in {value.casefold() for value in occupied}:
        raise ValueError(f'{name} is reserved for another step or study input.')


def _previous(study, step):
    """Recognize earlier runs without creating their layout in a new study."""
    if step == 'Step01':
        return study / '01-selection'
    if step == 'Step09':
        return study / '04-harmonization'
    imaging = study / '03-imaging'
    if step in ('Step04B', 'Step05'):
        return imaging
    if step == 'Step07' and any((imaging / item).exists() for item in
                                 ('cohort-iqms', 'iqms.json', 'finalization.json', 'clinical-inputs.json')):
        return imaging
    if step == 'Step08' and (imaging / 'analysis').exists():
        return imaging
    if step == 'Step04A':
        for old in (study_folders(study).metadata, study / '02-bids'):
            if (old / 'binding').is_dir():
                return old
    return None


def step_path(study, step, requested=None):
    """Look up an existing choice without creating files, including for dry runs."""
    _, saved = _folders(study)
    pinned = saved.get(step)
    if requested is not None:
        chosen = Path(requested).expanduser().absolute()
        if chosen.parent.resolve() != study or '..' in chosen.parts:
            raise ValueError(f'{step} must be directly inside {study}.')
        path = _validate(study, step, chosen.name)
        if pinned and pinned != path.name:
            raise ValueError(f'{step} already uses {pinned}. Resume there or use a new study.')
        if any(k != step and v.casefold() == path.name.casefold() for k, v in saved.items()):
            raise ValueError(f'{path} is reserved for another step.')
    elif pinned:
        path = study / pinned
    else:
        path = _validate(study, step, default_folder(study, step).name)
    if not pinned:
        previous = _previous(study, step)
        if previous is not None and (previous.exists() or previous.is_symlink()):
            if previous.is_symlink() or not previous.is_dir():
                raise ValueError(f'Redirected previous study directory: {previous}')
            if requested is not None or path.exists():
                raise ValueError(f'{step} already uses {previous}. Omit --step-dir to resume it.')
            return previous
    return path


@contextmanager
def reserve_step(study, step, requested=None, *, metadata_locked=False):
    """Publish the chosen name atomically under the study's metadata lock."""
    from support.start._study import stage_folder

    # Step 4A already holds this lock while validating its inputs and writing the handoff.
    lock = nullcontext() if metadata_locked else stage_folder(study, study_folders(study).metadata.name)
    with lock:
        target = step_path(study, step, requested)
        record, saved = _folders(study)
        if step not in saved and target.name not in RESERVED:
            if target.exists():
                entries = {item.name for item in target.iterdir()} - {'.DS_Store'}
                if step == 'Step06':
                    if (target / 'archives').is_symlink():
                        raise ValueError('Redirected batch archives.')
                    entries.discard('archives')
                if entries:
                    raise ValueError(f'Choose a new or empty output directory: {target}')
            if step == 'Step06' and any(key != 'Step00' for key in saved):
                raise ValueError('Use a separate workspace for a new cohort.')
        yield target
        if step not in saved and target.name not in RESERVED:
            saved[step] = target.name
            with NamedTemporaryFile(mode='w', dir=record.parent, delete=False) as out:
                pending = Path(out.name)
                try:
                    json.dump(saved, out, indent=2, sort_keys=True)
                    out.write('\n')
                    out.flush()
                    pending.replace(record)
                finally:
                    pending.unlink(missing_ok=True)


def register_step(study, step, requested=None, *, metadata_locked=False):
    # A resumable stage needs its location even if it stops after writing partial results.
    with reserve_step(study, step, requested, metadata_locked=metadata_locked) as target:
        return target


def processing_path(study, step, requested=None):
    """Find the execution records for a registered output or an earlier study."""
    if step not in PROCESSING_STEPS:
        raise ValueError(f'Unknown imaging step: {step}')
    public = step_path(study, step, requested)
    registry, saved = _folders(study)
    state = registry.parent / 'imaging' / step
    for path in (state.parent, state):
        if path.is_symlink() or (path.exists() and not path.is_dir()):
            raise ValueError(f'Invalid or redirected imaging state: {path}')
    entries = []
    if public.is_dir():
        entries = [p for p in public.iterdir() if p.name != '.DS_Store' and not p.name.startswith('._')]
    subjects = [p for p in entries if PARTICIPANT.fullmatch(p.name)]
    previous = study / '03-imaging'
    if public != previous and (previous.exists() or previous.is_symlink()):
        raise ValueError(f'Mixed imaging layouts for {step}: {public} and {previous}')
    if state.exists():
        record = state / 'output.json'
        if (saved.get(step) != public.name or record.is_symlink() or not record.is_file()
                or json.loads(record.read_text()) != {'step': step, 'public_folder': public.name}):
            raise ValueError(f'Missing or conflicting imaging state: {record}')
        if entries != subjects or any(p.is_symlink() or not p.is_dir() for p in subjects):
            raise ValueError(f'Mixed imaging layouts for {step}: {public}')
        return state
    if subjects:
        raise ValueError(f'Missing imaging state for participant outputs: {public}')
    return public


def register_processing(study, step, requested=None):
    """Keep the execution directory and its public destination paired across retries."""
    from support.start._study import settings, stage_folder

    with stage_folder(study, study_folders(study).metadata.name) as metadata:
        folder = processing_path(study, step, requested)
        public = register_step(study, step, requested, metadata_locked=True)
        if folder != public or public.name == '03-imaging':
            return folder
        if public.is_dir() and any(p.name != '.DS_Store' and not p.name.startswith('._') for p in public.iterdir()):
            # A previous numbered run left a lock or a stage-specific record in the public folder.
            markers = ('cohort.json', 'preprocessing.yaml', 'step3-inputs.json') if step == 'Step04B' else (
                'xcpd.json', 'processed-pairs.json')
            if any((public / name).is_file() and not (public / name).is_symlink()
                   for name in (*markers, '.running.lock')):
                return public
            raise ValueError(f'Unexpected files in the imaging output: {public}')
        state = metadata / 'imaging' / step
        state.parent.mkdir(mode=0o700, exist_ok=True)
        with TemporaryDirectory(dir=state.parent, prefix='.setup-') as temp:
            staging = Path(temp) / step
            staging.mkdir(mode=0o700)
            settings(staging / 'output.json', dict(step=step, public_folder=public.name))
            staging.rename(state)
        return state


def processing_study(folder):
    """Resolve both metadata-backed execution directories and direct study children."""
    if folder.parent.name == 'imaging' and folder.parent.parent.name in ('metadata', 'shared-metadata'):
        study = folder.parents[2]
        if processing_path(study, folder.name) != folder:
            raise ValueError(f'Unregistered imaging state: {folder}')
        return study
    return folder.parent


def public_output(folder):
    study = processing_study(folder)
    return folder if study == folder.parent else step_path(study, folder.name)


def merged_study(study):
    """Follow a Step 6 merge from its workspace or accept the merged cohort itself."""
    _, saved = _folders(study)
    if 'Step06' not in saved:
        return study
    root = study / saved['Step06'] / 'cohort'
    receipt = study_folders(root).metadata / 'archive-merge.json'
    if receipt.resolve() != receipt or not receipt.is_file():
        raise ValueError(f'Complete Step 6 before reviewing the cohort: {root}')
    return root


def imaging_path(study):
    """A restored cohort keeps its portable archive layout."""
    root = merged_study(study)
    if (study_folders(root).metadata / 'archive-merge.json').is_file():
        return root / '03-imaging'
    return processing_path(study, 'Step04B')


def derivative_root(folder):
    return (folder.parent if folder.name == '03-imaging' else folder) / 'derivatives'
