"""Exercise the documented Step 3 command with synthetic file names."""

import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import shutil
import subprocess
import sys

import pytest

from support.start._study import STEP2_DIR, STEP3_DIR

MODULE = Path(__file__).resolve().parents[2]
STEP = MODULE / '🔴03-bids'
PAIRS = [('999_S_0001', '2020-01-01', '801', '902'),
         ('999_S_0002', '2020-02-02', '803', '904')]


def documented_command():
    text = (STEP / 'README.md').read_text()
    section = text.split('## 🟩 Run', 1)[1].split('\n## ', 1)[0]
    return re.search(r'```sh\n(.*?)\n```', section, re.S).group(1)


def run_step(study, nifti_dir=None):
    command = [sys.executable, STEP / 'code/02_00_prepare_bids.py', study]
    if nifti_dir is not None:
        command.append(nifti_dir)
    return subprocess.run(command, env=dict(os.environ, PYTHONPATH=''), capture_output=True, text=True)


def make_inputs(study, nested):
    root = study / 'nifti_from_dicom' if nested else study
    files = {}
    for participant, date, epi, t1 in PAIRS:
        for kind, image in [('EPI', epi), ('T1', t1)]:
            stem = f'{participant}_{kind}_{date}_I{image}'
            for suffix in ('.nii.gz', '.json'):
                path = root / participant / kind / (stem + suffix)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'{"Manufacturer": "Example"}\n' if suffix == '.json' else f'synthetic {stem}'.encode())
                files[path.relative_to(study).as_posix()] = (path.stat().st_ino, path.read_bytes())
    return files


def snapshot(study):
    return {p.relative_to(study).as_posix(): (p.stat().st_ino, p.read_bytes())
            for p in study.rglob('*') if p.is_file()}


def safe_relative(value):
    path = PurePosixPath(value)
    assert value and not path.is_absolute() and '..' not in path.parts
    assert str(path) == value
    return path


def expected_destinations(dataset='bids'):
    result = set()
    for participant, _, epi, t1 in PAIRS:
        subject = 'sub-' + participant.replace('_', '')
        session = f'ses-EPII{epi}T1I{t1}'
        for folder, suffix in [('func', 'task-rest_bold'), ('anat', 'T1w')]:
            for ext in ('.nii.gz', '.json'):
                result.add(f'{dataset}/{subject}/{session}/{folder}/{subject}_{session}_{suffix}{ext}')
    return result


@pytest.mark.parametrize('destination', [STEP3_DIR, 'BIDS with spaces'])
def test_documented_run_needs_only_bids_code_and_shared_helpers(tmp_path, destination):
    base = tmp_path / 'common parent'
    module = base / 'adni-data-pipeline' / MODULE.name
    for path in (STEP / 'code', MODULE / 'support/start', MODULE / 'support/pipeline'):
        dst = module / path.relative_to(MODULE)
        dst.mkdir(parents=True)
        for script in path.glob('*.py'):
            shutil.copyfile(script, dst / script.name)
    study = base / 'adni-work'
    make_inputs(study / STEP2_DIR, nested=False)
    (study / destination).mkdir()
    command = documented_command().replace('BASE_DIR="/path/to/parent"', 'BASE_DIR=' + shlex.quote(str(base)))
    command = command.replace('"$REPO/RS-fMRI+T1/.venv/bin/python"', shlex.quote(sys.executable))
    if destination != STEP3_DIR:
        command = command.replace('STEP_NAME="Step03"', 'STEP_NAME=' + shlex.quote(destination))
    result = subprocess.run(['bash', '-eu', '-c', command], env=dict(os.environ, PYTHONPATH=''),
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert (study / 'metadata/bids_path_mapping.json').is_file()
    assert all((study / path).is_file() for path in expected_destinations(destination))
    assert json.loads((study / 'metadata/current.json').read_text())['root'] == str(study / destination)
    assert not (study / destination / STEP3_DIR).exists()


@pytest.mark.parametrize('nested', [False, True], ids=['direct', 'nifti-from-dicom'])
def test_standalone_run_retains_inputs_and_makes_independent_copies(tmp_path, nested):
    study = tmp_path / 'study with spaces'
    originals = make_inputs(study, nested)
    result = run_step(study)
    assert result.returncode == 0, result.stdout + result.stderr
    mapping = json.loads((study / 'metadata/bids_path_mapping.json').read_text())
    assert set(mapping) == {'files'}
    entries = mapping['files']
    assert len(entries) == len(originals)
    assert all(set(entry) == ({'original', 'bids', 'backup'} if entry['original'].endswith('.json') else {'original', 'bids'}) for entry in entries)
    assert {entry['original'] for entry in entries} == set(originals)
    assert {entry['bids'] for entry in entries} == expected_destinations()
    for entry in entries:
        original = study / safe_relative(entry['original'])
        target = study / safe_relative(entry['bids'])
        assert entry['bids'].startswith('bids/')
        assert (original.stat().st_ino, original.read_bytes()) == originals[entry['original']]
        assert not original.samefile(target)
        if original.name.endswith('.json'):
            backup = study / safe_relative(entry['backup'])
            assert not original.samefile(backup)
            assert backup.read_bytes() == original.read_bytes()
            metadata = json.loads(target.read_text())
            participant, kind, date, image = original.name.removesuffix('.json').rsplit('_', 3)
            assert metadata['Manufacturer'] == 'Example'
            assert metadata['ADNISubjectID'] == participant
            assert metadata['ImageID'] == image.removeprefix('I')
            assert metadata['StudyDate'] == date
            assert metadata.get('TaskName') == ('rest' if kind == 'EPI' else None)
        else:
            assert target.read_bytes() == original.read_bytes()
    assert not (study / 'bids/task-rest_bold.json').exists()
    assert not (study / 'bids/participants.tsv').exists()
    before = snapshot(study)
    assert run_step(study).returncode != 0
    after = snapshot(study)
    assert all(after.get(name) == value for name, value in before.items()
               if name in originals or name.startswith('bids/')
               or name == 'metadata/bids_path_mapping.json')
    assert {name for name in after if name.startswith('bids/')} == {
        name for name in before if name.startswith('bids/')}
    for entry in entries:
        target = study / entry.get('backup', entry['bids'])
        target.write_bytes(b'changed copy')
    assert snapshot(study).items() >= originals.items()


@pytest.mark.parametrize('problem', ['missing', 'mismatched', 'duplicate-id', 'competing',
                                     'existing-bids', 'existing-mapping', 'conflicting-metadata'])
def test_ambiguous_or_conflicting_input_is_unchanged(tmp_path, problem):
    study = tmp_path / 'study with spaces'
    make_inputs(study, True)
    root = study / 'nifti_from_dicom'
    epi = root / '999_S_0001/EPI/999_S_0001_EPI_2020-01-01_I801'
    if problem == 'missing':
        Path(str(epi) + '.json').unlink()
    elif problem == 'mismatched':
        Path(str(epi) + '.json').rename(Path(str(epi).replace('I801', 'I999') + '.json'))
    elif problem == 'duplicate-id':
        for ext in ('.nii.gz', '.json'):
            source = root / ('999_S_0002/EPI/999_S_0002_EPI_2020-02-02_I803' + ext)
            source.rename(Path(str(source).replace('I803', 'I801')))
    elif problem == 'competing':
        t1 = root / '999_S_0001/T1/999_S_0001_T1_2020-01-01_I902'
        for ext in ('.nii.gz', '.json'):
            Path(str(t1).replace('I902', 'I905') + ext).write_bytes(Path(str(t1) + ext).read_bytes())
    elif problem == 'conflicting-metadata':
        Path(str(epi) + '.json').write_text('{"ImageID": "999"}')
    elif problem == 'existing-bids':
        target = study / sorted(expected_destinations())[0]
        target.parent.mkdir(parents=True)
        target.write_bytes(b'existing destination')
    else:
        target = study / 'metadata/bids_path_mapping.json'
        target.parent.mkdir(parents=True)
        target.write_bytes(b'existing mapping')
    before = snapshot(study)
    result = run_step(study)
    assert result.returncode != 0, result.stdout + result.stderr
    after = snapshot(study)
    assert all(after.get(name) == value for name, value in before.items())
    assert not any(name.startswith('bids/sub-') and name not in before for name in after)


def test_shared_t1_has_independent_copies_and_one_backup_without_step1(tmp_path):
    study = tmp_path / 'study'
    files = make_inputs(study, False)
    extra = study / '999_S_0001/EPI/999_S_0001_EPI_2020-01-02_I805'
    extra.with_suffix('.nii.gz').write_bytes(b'another scan')
    extra.with_suffix('.json').write_text('{}')
    receipt = study / '01-selection/images/07.run-manifest.json'
    receipt.parent.mkdir(parents=True)
    receipt.write_text('intentionally unreadable as JSON')
    result = run_step(study)
    assert result.returncode == 0, result.stderr
    assert receipt.read_text() == 'intentionally unreadable as JSON'
    entries = json.loads((study / 'metadata/bids_path_mapping.json').read_text())['files']
    for original in [p for p in files if 'I902.' in p]:
        one, two = [study / item['bids'] for item in entries if item['original'] == original]
        if original.endswith('.json'):
            matching = [item for item in entries if item['original'] == original]
            assert matching[0]['backup'] == matching[1]['backup']
            assert one.read_bytes() == two.read_bytes()
            backup = study / matching[0]['backup']
            assert backup.read_bytes() == files[original][1] and not backup.samefile(study / original)
        else:
            assert one.read_bytes() == two.read_bytes() == files[original][1]
        assert not one.samefile(two) and not one.is_symlink() and not two.is_symlink()
        assert not one.samefile(study / original) and not two.samefile(study / original)


@pytest.mark.parametrize('problem', ['two-roots', 'link', 'wrong-participant', 'wrong-modality'])
def test_ambiguous_source_paths_never_move(tmp_path, problem):
    study = tmp_path / 'study'
    files = make_inputs(study, False)
    source = study / next(iter(files))
    if problem == 'two-roots':
        make_inputs(study, True)
    elif problem == 'link':
        saved = source.rename(tmp_path / 'other.nii.gz')
        source.symlink_to(saved)
    else:
        before, after = ('999_S_0001', '999_S_0002') if problem == 'wrong-participant' else ('EPI', 'T1')
        source.rename(source.with_name(source.name.replace(before, after)))
    before = snapshot(study)
    assert run_step(study).returncode != 0
    assert snapshot(study).items() >= before.items()
    assert not (study / 'bids').exists()
    assert not (study / 'metadata/bids_path_mapping.json').exists()


def test_recorded_custom_input_conflicts_with_default(tmp_path):
    from support.start._study import save_handoff

    study = tmp_path / 'study'
    custom = tmp_path / 'recorded input'
    files = make_inputs(study, True)
    make_inputs(custom, False)
    manifest = custom / 'sourcedata/conversion/conversion.json'
    manifest.parent.mkdir(parents=True)
    manifest.write_text('{}')
    (study / '02-bids').mkdir()
    save_handoff(study, 'nifti', custom, manifest)
    recorded = snapshot(custom)
    result = run_step(study)
    assert result.returncode != 0 and 'NIFTI_DIR' in result.stderr
    assert not (study / 'bids').exists() and not (study / 'metadata/bids_path_mapping.json').exists()
    assert snapshot(study).items() >= files.items() and snapshot(custom) == recorded

    result = run_step(study, study / 'nifti_from_dicom')
    assert result.returncode == 0, result.stderr
    assert snapshot(study).items() >= files.items()
    assert snapshot(custom) == recorded


@pytest.mark.parametrize('explicit', [False, True])
def test_missing_recorded_evidence_never_turns_into_unmanaged_input(tmp_path, explicit):
    from support.start._study import save_handoff

    study = tmp_path / 'study'
    files = make_inputs(study, True)
    root = study / 'nifti_from_dicom'
    manifest = root / 'sourcedata/conversion/conversion.json'
    manifest.parent.mkdir(parents=True)
    manifest.write_text('{}')
    (study / '02-bids').mkdir()
    save_handoff(study, 'nifti', root, manifest)
    manifest.parent.rename(tmp_path / 'detached evidence')
    result = run_step(study, root if explicit else None)
    assert result.returncode != 0 and 'conversion.json' in result.stderr
    assert snapshot(study).items() >= files.items()
    assert not (study / 'bids').exists() and not (study / 'metadata/bids_path_mapping.json').exists()


@pytest.mark.parametrize('problem', ['interrupted', 'corrupted'])
def test_failed_copy_never_publishes_or_changes_inputs(tmp_path, monkeypatch, problem):
    from importlib import import_module

    source = import_module('🔴03-bids.code._02_25_original_to_bids')
    study = tmp_path / 'study'
    files = make_inputs(study, False)
    copy = shutil.copyfile

    def interrupt(src, dst):
        if src.name.endswith('_I902.nii.gz'):
            if problem == 'interrupted':
                raise OSError('interrupted')
            dst.write_bytes(b'corrupted image')
        else:
            copy(src, dst)

    monkeypatch.setattr(shutil, 'copyfile', interrupt)
    with pytest.raises((OSError, ValueError), match='interrupted|Copy differs'):
        source.copy_to_bids(study, study, study / 'bids')
    assert snapshot(study) == files
    assert not (study / 'bids').exists()
    assert not list(study.glob('.adni-bids-*'))


@pytest.mark.parametrize('input_directory', [True, False])
@pytest.mark.parametrize('existing', ['absent', 'empty', 'nonempty'])
def test_sibling_dataset_from_study_or_input_directory(tmp_path, input_directory, existing):
    study = tmp_path / 'study with spaces'
    source, target = study / STEP2_DIR, study / STEP3_DIR
    originals = make_inputs(source, False)
    if existing != 'absent':
        target.mkdir()
    if existing == 'nonempty':
        (target / 'existing.txt').write_text('keep')
    result = run_step(source if input_directory else study)
    assert snapshot(source) == originals
    assert not (study / '02-bids').exists() and not (study / 'bids').exists()
    if existing == 'nonempty':
        assert result.returncode != 0
        assert (target / 'existing.txt').read_text() == 'keep'
        assert not (study / 'metadata/bids_path_mapping.json').exists()
        return
    assert result.returncode == 0, result.stderr
    assert (target / 'dataset_description.json').is_file()
    assert not (target / 'participants.tsv').exists() and not (target / 'task-rest_bold.json').exists()
    assert not (target / 'bids').exists()
    assert json.loads((study / 'metadata/current.json').read_text())['root'] == str(target)
    entries = json.loads((study / 'metadata/bids_path_mapping.json').read_text())['files']
    assert len(entries) == len(originals)
    for entry in entries:
        src = study / entry['original']
        dst = study / entry.get('backup', entry['bids'])
        assert src.is_relative_to(source) and dst.is_relative_to(target)
        assert src.read_bytes() == dst.read_bytes() and not src.samefile(dst)


@pytest.mark.parametrize('after_replace', [False, True])
def test_interrupted_current_record_preserves_a_consistent_dataset(tmp_path, monkeypatch, after_replace):
    from importlib import import_module
    from support.start._study import read_handoff

    source = import_module('🔴03-bids.code._02_25_original_to_bids')
    study = tmp_path / 'study'
    originals = make_inputs(study, False)
    (study / '02-bids').mkdir()
    current = study / '02-bids/current.json'
    mapping = study / 'metadata/bids_path_mapping.json'
    replace = Path.replace

    def interrupt(path, target):
        if target == current:
            if after_replace:
                replace(path, target)
            raise KeyboardInterrupt
        return replace(path, target)

    monkeypatch.setattr(Path, 'replace', interrupt)
    with pytest.raises(KeyboardInterrupt):
        source.copy_to_bids(study, study, study / 'bids')
    if not after_replace:
        assert not (study / 'bids').exists() and not mapping.exists()
        assert read_handoff(study) is None
        assert snapshot(study) == originals
        return

    assert read_handoff(study).root == study / 'bids'
    for entry in json.loads(mapping.read_text())['files']:
        assert (study / entry['bids']).is_file()
        path = study / entry.get('backup', entry['bids'])
        assert path.read_bytes() == originals[entry['original']][1]
        assert not (study / entry['original']).samefile(path)
