"""Choose one local output directory per numbered study step."""
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
import fcntl
import json
import os
from pathlib import Path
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


def _legacy(study):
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


def study_folders(study, selection=None):
    legacy = _legacy(study)
    base = selection or step_path(study, 'Step01')
    raw = base / '1.clinical-data'
    dicom = base / '3.downloaded-dcm'
    for path in (base, raw, dicom):
        if path.is_symlink() or (path.exists() and not path.is_dir()):
            raise ValueError(f'Invalid or redirected study folder: {path}')
    if not (raw.exists() or dicom.exists()) and any(
            path.exists() for path in (legacy.collections, legacy.tables, legacy.dicom, legacy.review)):
        return legacy
    return StudyFolders(raw, dicom, raw, legacy.metadata, raw)


def selected_data(study):
    base = step_path(study, 'Step01')
    current = base / '2.selected-data'
    old = base / 'images'
    if current.is_symlink() or old.is_symlink():
        raise ValueError(f'Redirected selection: {base}')
    return old if old.is_dir() and not current.exists() else current


@contextmanager
def study_lock(study):
    descriptor = os.open(study, os.O_RDONLY | os.O_DIRECTORY)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError(f'Another command is running in {study}') from exc
        yield study
    finally:
        os.close(descriptor)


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
            or name.endswith('_❌fail') or '/' in name or '\\' in name or any(ord(c) < 32 for c in name)
            or name.casefold() in {n.casefold() for n in _reserved_for_other_steps(step)}):
        raise ValueError(f'Choose a distinct folder name directly inside the study for {step}.')
    path = study / name
    if path.is_symlink() or (path.exists() and not path.is_dir()):
        raise ValueError(f'Missing or redirected step directory: {path}')
    return path


def _folders(study):
    record = _legacy(study).metadata / 'step-folders.json'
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
    saved = {key: name for key, name in saved.items() if (study / name).is_dir()
             and any((study / name).iterdir())}
    for path in study.iterdir() if study.is_dir() else ():
        if path.is_symlink() or not path.is_dir() or path.name.startswith('.') or path.name.endswith('_❌fail'):
            continue
        marker = path / '.stage.json'
        if marker.is_symlink():
            raise ValueError(f'Redirected stage marker: {marker}')
        if marker.is_file():
            step = json.loads(marker.read_text())['step']
        else:
            if path.name in RESERVED or path.name in (STEP_DEFAULTS['Step02'], STEP_DEFAULTS['Step03']):
                continue
            child = next((p for p in path.iterdir() if PARTICIPANT.fullmatch(p.name)
                          and not p.is_symlink() and (p / '.execution').is_dir()), None)
            if child is None:
                continue
            step = next((key for key in PROCESSING_STEPS if (child / '.execution' / key).is_dir()), None)
            if not step:
                continue
        _validate(study, step, path.name)
        if saved.setdefault(step, path.name) != path.name:
            raise ValueError(f'Multiple folders for {step}.')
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
        for old in (_legacy(study).metadata, study / '02-bids'):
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
    """Record the stage identity only inside the output after successful setup."""
    from support.start._study import settings

    # Step 4A already holds this lock while validating its inputs and writing the handoff.
    lock = nullcontext() if metadata_locked else study_lock(study)
    with lock:
        target = step_path(study, step, requested)
        _, saved = _folders(study)
        if step not in saved and target.name not in RESERVED:
            if target.exists():
                entries = {item.name for item in target.iterdir()} - {'.DS_Store'}
                if step == 'Step01':
                    entries -= {'1.clinical-data', '3.downloaded-dcm'}
                if step == 'Step06':
                    if (target / 'archives').is_symlink():
                        raise ValueError('Redirected batch archives.')
                    entries.discard('archives')
                if entries:
                    raise ValueError(f'Choose a new or empty output directory: {target}')
            if step == 'Step06' and set(saved) & {'Step01', 'Step04A', 'Step04B', 'Step05'}:
                raise ValueError('Use a separate workspace for a new cohort.')
        yield target
        if step not in saved and target.name not in RESERVED:
            target.mkdir(mode=0o700, exist_ok=True)
            settings(target / '.stage.json', {'step': step})


def register_step(study, step, requested=None, *, metadata_locked=False):
    with reserve_step(study, step, requested, metadata_locked=metadata_locked) as target:
        return target


_subject = ContextVar('processing_subject', default=None)


@contextmanager
def processing_subject(ptid):
    if not PARTICIPANT.fullmatch(ptid):
        raise ValueError(f'Invalid participant: {ptid}')
    token = _subject.set(ptid)
    try:
        yield
    finally:
        _subject.reset(token)


def _runtime(public, step, ptid):
    folder = public / ptid / '.execution' / step
    if folder.resolve() != folder or (folder.exists() and not folder.is_dir()):
        raise ValueError(f'Redirected imaging state: {folder}')
    marker = folder / 'output.json'
    if folder.exists() and (marker.is_symlink() or not marker.is_file() or
                            json.loads(marker.read_text()) != dict(step=step, public_folder=public.name, subject=ptid)):
        raise ValueError(f'Missing or conflicting imaging state: {marker}')
    return folder


def processing_subjects(study, step, requested=None):
    public = step_path(study, step, requested)
    if not public.is_dir():
        return {}
    subjects = {}
    for child in sorted(public.iterdir()):
        if not PARTICIPANT.fullmatch(child.name):
            continue
        if child.is_symlink() or not child.is_dir():
            raise ValueError(f'Redirected participant output: {child}')
        if (child / '.execution').exists():
            folder = _runtime(public, step, child.name)
            if not folder.is_dir():
                raise ValueError(f'Missing imaging state: {folder}')
            subjects[child.name] = folder
    return subjects


def processing_path(study, step, requested=None):
    if step not in PROCESSING_STEPS:
        raise ValueError(f'Unknown imaging step: {step}')
    public = step_path(study, step, requested)
    if public.name == '03-imaging':
        return public
    if (study / '03-imaging').exists():
        raise ValueError(f'Mixed imaging layouts for {step}: {public}')
    ptid = _subject.get()
    if ptid:
        return _runtime(public, step, ptid)
    subjects = processing_subjects(study, step, requested)
    if subjects:
        return next(iter(subjects.values())) if len(subjects) == 1 else public
    if public.is_dir() and any(PARTICIPANT.fullmatch(p.name) for p in public.iterdir()):
        state = _legacy(study).metadata / 'imaging' / step
        marker = state / 'output.json'
        if (marker.resolve() != marker or not marker.is_file() or
                json.loads(marker.read_text()) != dict(step=step, public_folder=public.name)):
            raise ValueError(f'Missing imaging state for participant outputs: {public}')
        return state
    return public


def register_processing(study, step, requested=None):
    from support.start._study import settings

    with study_lock(study):
        public = step_path(study, step, requested)
        folder = processing_path(study, step, requested)
        ptid = _subject.get()
        if not ptid:
            if folder != public or public.name == '03-imaging' or (public / '.stage.json').exists():
                return folder
            raise ValueError('Select a participant before starting imaging.')
        if public.exists():
            for child in public.iterdir():
                if child.name == '.DS_Store' or child.name.startswith('._'):
                    continue
                if child.is_symlink() or not PARTICIPANT.fullmatch(child.name) or not child.is_dir():
                    raise ValueError(f'Unexpected files in the imaging output: {public}')
        if not folder.exists() and (public / ptid).exists():
            raise ValueError(f'Missing imaging state for participant outputs: {public / ptid}')
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        settings(folder / 'output.json', dict(step=step, public_folder=public.name, subject=ptid))
        return folder


def processing_study(folder):
    if folder.parent.name == '.execution' and folder.name in PROCESSING_STEPS:
        return folder.parents[3]
    if folder.parent.name == 'imaging' and folder.parent.parent.name in ('metadata', 'shared-metadata'):
        study = folder.parents[2]
        if processing_path(study, folder.name) != folder:
            raise ValueError(f'Unregistered imaging state: {folder}')
        return study
    return folder.parent


def public_output(folder):
    if folder.parent.name == '.execution' and folder.name in PROCESSING_STEPS:
        return folder.parents[2]
    study = processing_study(folder)
    return folder if study == folder.parent else step_path(study, folder.name)


def work_area(folder):
    return (folder if folder.parent.name == '.execution' else processing_study(folder)) / 'work'


def postprocessing_pair(post, pair):
    if post.parent.name != '.execution':
        return pair
    if pair.parent.name != post.parents[1].name or pair.name in ('', '.', '..'):
        raise ValueError(f'XCP-D participant and preprocessing pair differ: {pair}')
    target = post / 'results' / pair.parent.name / pair.name
    if target.resolve() != target:
        raise ValueError(f'Redirected XCP-D output: {target}')
    return target


def merge_receipt(root):
    current = root / 'archive-merge.json'
    old = _legacy(root).metadata / current.name
    if current.is_symlink() or old.is_symlink():
        raise ValueError(f'Redirected merge receipt: {root}')
    return old if old.is_file() and not current.exists() else current


def merged_study(study):
    """Follow a Step 6 merge from its workspace or accept the merged cohort itself."""
    _, saved = _folders(study)
    if 'Step06' not in saved:
        return study
    root = study / saved['Step06'] / 'cohort'
    receipt = merge_receipt(root)
    if receipt.resolve() != receipt or not receipt.is_file():
        raise ValueError(f'Complete Step 6 before reviewing the cohort: {root}')
    return root


def imaging_path(study):
    """A restored cohort keeps its portable archive layout."""
    root = merged_study(study)
    if (merge_receipt(root)).is_file():
        return root / '03-imaging'
    return processing_path(study, 'Step04B')


def derivative_root(folder):
    return (folder.parent if folder.name == '03-imaging' else folder) / 'derivatives'
