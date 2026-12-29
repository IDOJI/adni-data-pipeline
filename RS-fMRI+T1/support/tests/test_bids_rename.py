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


MODULE = Path(__file__).resolve().parents[2]
STEP = MODULE / '🔴03-bids'
PAIRS = [('999_S_0001', '2020-01-01', '801', '902'),
         ('999_S_0002', '2020-02-02', '803', '904')]


def documented_command():
    text = (STEP / 'README.md').read_text()
    section = text.split('## 🟩 Run', 1)[1].split('\n## ', 1)[0]
    return re.search(r'```sh\n(.*?)\n```', section, re.S).group(1)


def run_step(study, nifti_dir=None, *, module=MODULE):
    command = documented_command().replace(
        '"$REPO/RS-fMRI+T1/.venv/bin/python"', shlex.quote(sys.executable), 1)
    if nifti_dir is not None:
        command += ' ' + shlex.quote(str(nifti_dir))
    env = dict(os.environ, REPO=str(module.parent), ADNI_WORK_DIR=str(study), PYTHONPATH='')
    return subprocess.run(['bash', '-eu', '-c', command], env=env,
                          capture_output=True, text=True)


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


def expected_destinations():
    result = set()
    for participant, _, epi, t1 in PAIRS:
        subject = 'sub-' + participant.replace('_', '')
        session = f'ses-EPII{epi}T1I{t1}'
        for folder, suffix in [('func', 'task-rest_bold'), ('anat', 'T1w')]:
            for ext in ('.nii.gz', '.json'):
                result.add(f'bids/{subject}/{session}/{folder}/{subject}_{session}_{suffix}{ext}')
    return result


def test_documented_run_needs_only_bids_code_and_shared_helpers(tmp_path):
    module = tmp_path / 'isolated repo' / MODULE.name
    for path in (STEP / 'code', MODULE / 'support/start', MODULE / 'support/pipeline'):
        dst = module / path.relative_to(MODULE)
        dst.mkdir(parents=True)
        for script in path.glob('*.py'):
            shutil.copyfile(script, dst / script.name)
    study = tmp_path / 'participants'
    make_inputs(study, nested=False)
    result = run_step(study, module=module)
    assert result.returncode == 0, result.stderr
    assert (study / 'metadata/bids_path_mapping.json').is_file()
    assert all((study / path).is_file() for path in expected_destinations())


@pytest.mark.parametrize('nested', [False, True], ids=['direct', 'nifti-from-dicom'])
def test_documented_run_moves_and_can_restore(tmp_path, nested):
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
        assert not original.exists()
        if original.name.endswith('.json'):
            backup = study / safe_relative(entry['backup'])
            assert (backup.stat().st_ino, backup.read_bytes()) == originals[entry['original']]
            metadata = json.loads(target.read_text())
            participant, kind, date, image = original.name.removesuffix('.json').rsplit('_', 3)
            assert metadata['Manufacturer'] == 'Example'
            assert metadata['ADNISubjectID'] == participant
            assert metadata['ImageID'] == image.removeprefix('I')
            assert metadata['StudyDate'] == date
            assert metadata.get('TaskName') == ('rest' if kind == 'EPI' else None)
        else:
            assert (target.stat().st_ino, target.read_bytes()) == originals[entry['original']]
    shared = json.loads((study / 'bids/task-rest_bold.json').read_text())
    assert shared['TaskName'] == 'rest'
    before = snapshot(study)
    run_step(study)
    after = snapshot(study)
    assert all(after.get(name) == value for name, value in before.items()
               if name in originals or name.startswith('bids/')
               or name == 'metadata/bids_path_mapping.json')
    assert {name for name in after if name.startswith('bids/')} == {
        name for name in before if name.startswith('bids/')}
    for entry in entries:
        original = study / entry['original']
        original.parent.mkdir(parents=True, exist_ok=True)
        (study / entry.get('backup', entry['bids'])).rename(original)
    for name, expected in originals.items():
        path = study / name
        assert (path.stat().st_ino, path.read_bytes()) == expected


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


def test_shared_t1_maps_each_name_without_copying_or_reading_step1(tmp_path):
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
            assert (backup.stat().st_ino, backup.read_bytes()) == files[original]
        else:
            assert one.samefile(two) and not one.is_symlink() and not two.is_symlink()
            assert (one.stat().st_ino, one.read_bytes()) == files[original]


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
    assert all(not (study / name).exists() for name in files)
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


@pytest.mark.parametrize('block_recovery', [False, True])
def test_journal_precedes_first_move_and_protects_interrupted_files(tmp_path, monkeypatch, block_recovery):
    from importlib import import_module

    source = import_module('🔴03-bids.code._02_25_original_to_bids')
    study = tmp_path / 'study'
    files = make_inputs(study, False)
    mapping = study / 'metadata/bids_path_mapping.json'
    rename = Path.rename
    started = []

    def interrupt(path, target):
        if path.relative_to(study).as_posix() in files:
            entries = json.loads(mapping.read_text())['files']
            assert len(entries) == len(files)
            assert any(study / e['original'] == path and study / e.get('backup', e['bids']) == target for e in entries)
            if len(started) == 3:
                if block_recovery:
                    started[0].write_bytes(b'new unrelated file')
                raise OSError('interrupted')
            started.append(path)
        return rename(path, target)

    monkeypatch.setattr(Path, 'rename', interrupt)
    with pytest.raises((OSError, RuntimeError), match='interrupted|recovery'):
        source.rename_to_bids(study, study, study / 'bids')
    assert len(started) == 3 and not (study / '02-bids/current.json').exists()
    if block_recovery:
        assert started[0].read_bytes() == b'new unrelated file'
        for e in json.loads(mapping.read_text())['files']:
            old, new = study / e['original'], study / e.get('backup', e['bids'])
            path = new if new.exists() else old
            assert (path.stat().st_ino, path.read_bytes()) == files[e['original']]
    else:
        assert not mapping.exists() and not (study / 'bids').exists()
        assert snapshot(study) == files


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
        source.rename_to_bids(study, study, study / 'bids')
    if not after_replace:
        assert not (study / 'bids').exists() and not mapping.exists()
        assert read_handoff(study) is None
        assert snapshot(study) == originals
        return

    assert read_handoff(study).root == study / 'bids'
    for entry in json.loads(mapping.read_text())['files']:
        assert (study / entry['bids']).is_file()
        path = study / entry.get('backup', entry['bids'])
        assert (path.stat().st_ino, path.read_bytes()) == originals[entry['original']]
