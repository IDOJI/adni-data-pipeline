"""Exercise the documented Step 3 command with synthetic file names."""

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import shutil
import subprocess
import sys

from openpyxl import load_workbook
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


def run_step(study, nifti_dir=None, *, batch_id=None):
    command = [sys.executable, STEP / 'code/02_00_prepare_bids.py', study]
    if nifti_dir is not None:
        command.append(nifti_dir)
    if batch_id is not None:
        command.extend(['--batch-id', batch_id])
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


@pytest.mark.parametrize('input_name, destination', [
    ('Step02', 'Step03'),
    (STEP2_DIR, STEP3_DIR), ('Step2', STEP3_DIR), ('Input with spaces', 'BIDS with spaces'),
])
def test_documented_run_needs_only_bids_code_and_shared_helpers(tmp_path, input_name, destination):
    repo = tmp_path / 'checkout with spaces'
    module = repo / MODULE.name
    for path in (STEP / 'code', STEP / 'code/internal', MODULE / 'support/start', MODULE / 'support/pipeline'):
        dst = module / path.relative_to(MODULE)
        dst.mkdir(parents=True)
        for script in path.glob('*.py'):
            shutil.copyfile(script, dst / script.name)
    python = module / '.venv/bin/python'
    python.parent.mkdir(parents=True)
    python.symlink_to(sys.executable)
    study = tmp_path / 'separate data' / 'study with spaces'
    make_inputs(study / input_name, nested=False)
    if input_name != STEP2_DIR:
        # Automatic discovery would select this other folder.
        make_inputs(study / STEP2_DIR, nested=False)
    (study / destination).mkdir()
    command = documented_command().replace('REPO="/path/to/adni-data-pipeline"', 'REPO=' + shlex.quote(str(repo)))
    command = command.replace('ADNI_WORK_DIR="/path/to/adni-work"', 'ADNI_WORK_DIR=' + shlex.quote(str(study)))
    if input_name != STEP2_DIR:
        command = command.replace(f'PREVIOUS_STEP="{STEP2_DIR}"', 'PREVIOUS_STEP=' + shlex.quote(input_name))
    if destination != STEP3_DIR:
        command = command.replace(f'STEP_NAME="{STEP3_DIR}"', 'STEP_NAME=' + shlex.quote(destination))
    result = subprocess.run(['bash', '-eu', '-c', command], cwd=tmp_path, env=dict(os.environ, PYTHONPATH=''),
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    mapping = study / destination / 'sub-999S0001/sub-999S0001_mapping.json'
    session, = json.loads(mapping.read_text())['Sessions']
    assert session['Source']['Step2Root'] == str(study / input_name)
    assert not (study / 'metadata/bids_path_mapping.json').exists()
    assert all((study / path).is_file() for path in expected_destinations(destination))
    assert not (study / 'metadata/current.json').exists()
    assert not (study / destination / 'sourcedata').exists()
    assert not (study / destination / STEP3_DIR).exists()
    assert not (study / (destination + '_❌fail')).exists()
    assert not (study / (destination + '_failed')).exists()


def test_older_numbered_folders_are_used_without_creating_parallel_outputs(tmp_path):
    study = tmp_path / 'study'
    make_inputs(study / 'Step02', nested=False)
    (study / 'Step03').mkdir()
    result = run_step(study)
    assert result.returncode == 0, result.stderr
    assert (study / 'Step03/sub-999S0001/sub-999S0001_mapping.json').is_file()
    assert not (study / STEP3_DIR).exists()
    make_inputs(study / STEP2_DIR, nested=False)
    result = run_step(study)
    assert result.returncode != 0 and 'multiple input locations' in result.stderr
    assert not (study / STEP3_DIR).exists()


@pytest.mark.parametrize('nested', [False, True], ids=['direct', 'nifti-from-dicom'])
def test_standalone_run_retains_inputs_and_makes_independent_copies(tmp_path, nested):
    study = tmp_path / 'study with spaces'
    originals = make_inputs(study, nested)
    result = run_step(study)
    assert result.returncode == 0, result.stdout + result.stderr
    root = study / 'nifti_from_dicom' if nested else study
    bids = study / 'bids'
    assert not (bids / 'sourcedata').exists()
    assert not (study / '02-bids/current.json').exists()
    assert (bids / '.bidsignore').read_text() == 'sub-*/sub-*_mapping.json\n'
    assert not (bids / 'README').exists()
    assert not (bids / 'adni_verification.json').exists()
    assert not list(bids.rglob('*_scans.tsv'))
    assert len(list(bids.glob('sub-*/sub-*_mapping.json'))) == len(PAIRS)
    mapped, targets, copies = set(), set(), []
    for participant, date, epi, t1 in PAIRS:
        subject = 'sub-' + participant.replace('_', '')
        mapping = bids / subject / f'{subject}_mapping.json'
        data = json.loads(mapping.read_text())
        assert data['SubjectID'] == participant and data['BIDSSubjectID'] == subject
        session, = data['Sessions']
        assert session['Source']['Step2Root'] == str(root)
        assert session['BatchID'] == study.name and session['SessionID'] == f'ses-EPII{epi}T1I{t1}'
        for role, image, counterpart in [('FMRI', epi, t1), ('T1', t1, epi)]:
            scan = session[role]
            assert 'SeriesInstanceUID' not in scan
            assert (scan['ImageID'], scan['StudyDate']) == (image, date)
            stem = root / safe_relative(scan['OriginalStem'])
            dest = bids / safe_relative(scan['BIDSStem'])
            for ext in ('.nii.gz', '.json'):
                original, target = stem.with_suffix(ext), dest.with_suffix(ext)
                name = original.relative_to(study).as_posix()
                mapped.add(name)
                targets.add(target.relative_to(study).as_posix())
                assert (original.stat().st_ino, original.read_bytes()) == originals[name]
                assert not original.samefile(target)
                if ext == '.nii.gz':
                    assert target.read_bytes() == original.read_bytes()
                    assert scan['NiftiSHA256'] == hashlib.sha256(target.read_bytes()).hexdigest()
                    copies.append(target)
                    continue
                assert scan['OriginalJSONSHA256'] == hashlib.sha256(original.read_bytes()).hexdigest()
                assert scan['BIDSJSONSHA256'] == hashlib.sha256(target.read_bytes()).hexdigest()
                expected = dict(Manufacturer='Example', ADNISubjectID=participant, ImageID=image, StudyDate=date)
                if role == 'FMRI':
                    expected.update(TaskName='rest', MatchedT1ImageID=counterpart)
                else:
                    expected.update(MatchedFMRIImageID=counterpart)
                assert json.loads(target.read_text()) == expected
                copies.append(target)
    assert mapped == set(originals) and targets == expected_destinations()
    assert not (study / 'metadata/bids_path_mapping.json').exists()
    assert not (study / 'bids/task-rest_bold.json').exists()
    assert not (study / 'bids/participants.tsv').exists()
    before = snapshot(study)
    assert run_step(study).returncode != 0
    after = snapshot(study)
    assert all(after.get(name) == value for name, value in before.items()
               if name in originals or name.startswith('bids/'))
    assert {name for name in after if name.startswith('bids/')} == {
        name for name in before if name.startswith('bids/')}
    for target in copies:
        target.write_bytes(b'changed copy')
    assert snapshot(study).items() >= originals.items()


@pytest.mark.parametrize('problem', ['missing', 'mismatched', 'duplicate-id',
                                     'existing-bids', 'conflicting-metadata', 'conflicting-pair'])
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
    elif problem == 'conflicting-metadata':
        Path(str(epi) + '.json').write_text('{"ImageID": "999"}')
    elif problem == 'existing-bids':
        target = study / sorted(expected_destinations())[0]
        target.parent.mkdir(parents=True)
        target.write_bytes(b'existing destination')
    else:
        epi.with_suffix('.json').write_text('{"MatchedT1ImageID": "999"}')
    before = snapshot(study)
    result = run_step(study)
    assert result.returncode != 0, result.stdout + result.stderr
    after = snapshot(study)
    assert all(after.get(name) == value for name, value in before.items())
    assert not any(name.startswith('bids/sub-') and name not in before for name in after)


def test_filename_pairing_uses_the_nearest_scan_and_skips_only_unmatched_epi(tmp_path):
    study = tmp_path / 'study with spaces'
    root = study / STEP2_DIR
    for kind, scans in [
            ('T1', [('2020-02-01', '900'), ('2020-02-11', '901'), ('2020-04-20', '902'), ('2020-04-20', '903')]),
            ('EPI', [('2020-01-03', '800'), ('2020-01-04', '801'), ('2020-02-01', '802'),
                     ('2020-02-06', '803'), ('2020-02-07', '804'), ('2020-03-10', '805'),
                     ('2020-04-20', '806')])]:
        folder = root / '999_S_0001' / kind
        folder.mkdir(parents=True)
        for day, iid in scans:
            stem = folder / f'999_S_0001_{kind}_{day}_I{iid}'
            stem.with_suffix('.json').write_text('{}')
            stem.with_suffix('.nii.gz').write_bytes(iid.encode())
    before = snapshot(root)
    result = run_step(study)
    assert result.returncode == 0, result.stderr
    assert 'I800' in result.stderr and 'within 28 days' in result.stderr
    assert 'I803' in result.stderr and 'I806' in result.stderr and 'Tied nearest' in result.stderr
    mapping, = (study / STEP3_DIR).glob('sub-*/*_mapping.json')
    sessions = json.loads(mapping.read_text())['Sessions']
    assert {s['FMRI']['ImageID']: s['T1']['ImageID'] for s in sessions} == {
        '801': '900', '802': '900', '804': '901', '805': '901'}
    assert 'Copied 6 acquisitions' in result.stdout
    folder = study / (STEP3_DIR + '_❌fail')
    workbook = folder / 'failed_scans.xlsx'
    assert list(folder.iterdir()) == [workbook]
    assert str(workbook) in result.stderr
    assert not (study / (STEP3_DIR + '_fail')).exists()
    sheet = load_workbook(workbook).active
    assert sheet.freeze_panes == 'A2' and sheet.auto_filter.ref == 'A1:G4'
    header, far, tied, duplicate = sheet.values
    assert header == ('Subject ID', 'EPI Image ID', 'EPI Date', 'Candidate T1 ID',
                      'T1 Date', 'Δ Days', 'Error Message')
    assert far[:6] == ('999_S_0001', 'I800', '2020-01-03', 'I900', '2020-02-01', 29)
    assert '28 days' in far[-1]
    assert tied[1:6] == ('I803', '2020-02-06', 'I900, I901', '2020-02-01, 2020-02-11', '-5, +5')
    assert duplicate[1:6] == ('I806', '2020-04-20', 'I902, I903', '2020-04-20, 2020-04-20', '0, 0')
    assert 'Tied' in tied[-1] and 'Tied' in duplicate[-1]
    assert snapshot(root) == before and not list(study.rglob('cross-date-pairs.tsv'))


@pytest.mark.parametrize('gap,limit,success', [(28, 28, True), (29, 28, False), (1, 0, False), (0, 0, True)])
def test_single_t1_still_obeys_the_date_limit(tmp_path, gap, limit, success):
    study = tmp_path / 'study'
    root = study / STEP2_DIR
    for kind, day, iid in [('EPI', gap + 1, '801'), ('T1', 1, '901')]:
        stem = root / '999_S_0001' / kind / f'999_S_0001_{kind}_2020-01-{day:02d}_I{iid}'
        stem.parent.mkdir(parents=True)
        stem.with_suffix('.json').write_text('{}')
        stem.with_suffix('.nii.gz').write_bytes(iid.encode())
    result = subprocess.run([sys.executable, STEP / 'code/02_00_prepare_bids.py', study,
                             '--max-pair-days', str(limit)], capture_output=True, text=True)
    assert (result.returncode == 0) == success, result.stderr
    assert (study / STEP3_DIR).exists() == success
    report = study / (STEP3_DIR + '_❌fail') / 'failed_scans.xlsx'
    if success:
        assert not report.parent.exists()
    else:
        assert 'No unambiguous' in result.stderr and str(report) in result.stderr
        header, row = load_workbook(report).active.values
        assert row[3:6] == ('I901', '2020-01-01', -gap)
        assert f'within {limit} days' in row[-1]


def test_saved_unmatched_epi_without_t1_uses_custom_folder(tmp_path):
    study = tmp_path / 'study'
    root = study / STEP2_DIR
    stem = root / '999_S_0001/EPI/999_S_0001_EPI_2020-01-01_I801'
    stem.parent.mkdir(parents=True)
    stem.with_suffix('.json').write_text('{}')
    stem.with_suffix('.nii.gz').write_bytes(b'input')
    destination = study / 'My BIDS'
    log = study / 'My BIDS_❌fail/runs/example/run.json'
    log.parent.mkdir(parents=True)
    log.write_text('{}')
    cmd = [sys.executable, STEP / 'code/02_00_prepare_bids.py', study, root, '--bids', destination]
    result = subprocess.run(cmd, capture_output=True, text=True)
    report = study / 'My BIDS_❌fail/failed_scans.xlsx'
    assert result.returncode == 1 and str(report) in result.stderr
    assert not destination.exists()
    _, row = load_workbook(report).active.values
    assert row[:6] == ('999_S_0001', 'I801', '2020-01-01', None, None, None)
    assert 'No T1w available' in row[-1]
    saved = report.read_bytes()
    assert subprocess.run(cmd, capture_output=True).returncode != 0
    assert report.read_bytes() == saved and not destination.exists()
    assert log.read_text() == '{}'
    for ext in ('.json', '.nii.gz'):
        original = stem.with_suffix(ext)
        original.rename(original.with_name(original.name.replace('I801', 'I802')))
    assert subprocess.run(cmd, capture_output=True).returncode != 0
    assert (report.parent / ('failed_scans-' + hashlib.sha256(saved).hexdigest() + '.xlsx')).read_bytes() == saved
    assert list(load_workbook(report).active.values)[1][1] == 'I802'
    assert log.read_text() == '{}'


def test_selection_without_a_mapping_uses_dates(tmp_path):
    study = tmp_path / 'study'
    make_inputs(study / STEP2_DIR, nested=False)
    receipt = study / 'Step01_selection/images/07.run-manifest.json'
    receipt.parent.mkdir(parents=True)
    receipt.write_text(json.dumps(dict(kind='image_pair_selection_v4', inputs={}, outputs={})))
    result = run_step(study)
    assert result.returncode == 0, result.stderr
    assert len(list((study / STEP3_DIR).glob('sub-*/ses-*'))) == 2


def test_shared_t1_has_independent_copies_without_step1(tmp_path):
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
    bids = study / 'bids'
    data = json.loads((bids / 'sub-999S0001/sub-999S0001_mapping.json').read_text())
    one, two = [session['T1'] for session in data['Sessions']]
    assert one['OriginalStem'] == two['OriginalStem']
    assert one['OriginalJSONSHA256'] == two['OriginalJSONSHA256']
    assert one['NiftiSHA256'] == two['NiftiSHA256']
    assert one['BIDSJSONSHA256'] != two['BIDSJSONSHA256']
    assert not (bids / 'sourcedata').exists()
    original = one['OriginalStem'] + '.json'
    assert (study / original).read_bytes() == files[original][1]
    assert one['OriginalJSONSHA256'] == hashlib.sha256(files[original][1]).hexdigest()
    for ext in ('.json', '.nii.gz'):
        first, second = [(bids / item['BIDSStem']).with_suffix(ext) for item in (one, two)]
        if ext == '.json':
            assert [json.loads(p.read_text())['MatchedFMRIImageID'] for p in (first, second)] == ['801', '805']
        else:
            assert first.read_bytes() == second.read_bytes() == files[one['OriginalStem'] + ext][1]
        assert not first.samefile(second) and not first.is_symlink() and not second.is_symlink()
        assert not first.samefile(study / original) and not second.samefile(study / original)


def test_batch_id_and_legacy_mapping(tmp_path):
    study = tmp_path / 'study'
    make_inputs(study, False)
    legacy = study / 'metadata/bids_path_mapping.json'
    legacy.parent.mkdir()
    legacy.write_bytes(b'existing mapping')
    result = run_step(study)
    assert legacy.read_bytes() == b'existing mapping'
    assert not (study / 'metadata/bids_path_mapping-2.json').exists()
    assert result.returncode == 0, result.stderr
    mapping = json.loads((study / 'bids/sub-999S0001/sub-999S0001_mapping.json').read_text())
    assert mapping['Sessions'][0]['BatchID'] == study.name
    assert run_step(study, batch_id='Batch_001').returncode != 0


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


@pytest.mark.parametrize('problem', ['none', 'held', 'missing', 'incomplete', 'changed-audit'])
def test_explicit_input_checks_local_step2_evidence(tmp_path, problem):
    from support.pipeline import _scan_contract as conversion
    from support.pipeline._shared import sha

    study = tmp_path / 'study'
    earlier, latest = study / STEP2_DIR, study / 'revised input'
    originals = make_inputs(earlier, False)
    make_inputs(latest, False)
    evidence = latest / conversion.EVIDENCE
    (evidence / 'series').mkdir(parents=True)
    records = []
    for image in sorted(latest.glob('*/*/*.nii.gz')):
        ptid, modality, date, token = image.name.removesuffix('.nii.gz').rsplit('_', 3)
        iid = token[1:]
        uid = '1.2.' + iid
        manifest = evidence / 'series' / f'{token}.json'
        conversion.save(manifest, dict(image_id=iid, series_uid=uid, instances=['synthetic.dcm']))
        records.append(dict(SOURCE_PTID=ptid, MODALITY=modality, STUDY_DATE=date, SOURCE_IMAGE_ID=iid,
                            SERIES_UID=uid, ORIGINAL_NIFTI=str(image.relative_to(latest)), NIFTI_SHA256=sha(image),
                            CONVERTED_JSON_SHA256=sha(image.with_suffix('').with_suffix('.json')),
                            DICOM_MANIFEST_SHA256=sha(manifest)))
    audits = [dict(IMAGE_ID=row['SOURCE_IMAGE_ID'], status='converted') for row in records]
    if problem in ('held', 'missing'):
        audits.append(dict(IMAGE_ID='999', status='held' if problem == 'held' else 'missing_dicom'))
    conversion.write_evidence(evidence, records, audits, conversion.ORIGINAL_HASH_FIELDS, conversion.AUDIT_FIELDS,
                              None, None)
    if problem == 'incomplete':
        (evidence / 'conversion.json').unlink()
    if problem == 'changed-audit':
        (evidence / 'conversion-audit.tsv').write_text('changed')
    before = snapshot(latest)
    result = run_step(study, latest)
    output = study / STEP3_DIR
    assert snapshot(earlier) == originals and snapshot(latest) == before
    if problem != 'none':
        assert result.returncode == 1
        assert ('held or missing' if problem in ('held', 'missing') else 'evidence') in result.stderr
        assert not output.exists() and not (study / 'metadata/current.json').exists()
        return
    assert result.returncode == 0, result.stderr
    mapping = json.loads((output / 'sub-999S0001/sub-999S0001_mapping.json').read_text())
    session, = mapping['Sessions']
    assert session['Source']['Step2Root'] == str(latest)
    assert not (output / 'sourcedata').exists()


@pytest.mark.parametrize('explicit', [False, True])
def test_old_step2_record_is_ignored(tmp_path, explicit):
    study = tmp_path / 'study'
    default, custom = study / STEP2_DIR, study / 'Step2'
    make_inputs(default, False)
    make_inputs(custom, False)
    stale = study / 'metadata/nifti.json'
    stale.parent.mkdir()
    stale.write_bytes(b'unreadable legacy record')
    selected = custom if explicit else default
    result = run_step(study, custom if explicit else None)
    assert result.returncode == 0, result.stderr
    mapping = json.loads((study / STEP3_DIR / 'sub-999S0001/sub-999S0001_mapping.json').read_text())
    assert mapping['Sessions'][0]['Source']['Step2Root'] == str(selected)
    assert stale.read_bytes() == b'unreadable legacy record'


def test_ambiguous_folders_require_an_explicit_input(tmp_path):
    study = tmp_path / 'study'
    make_inputs(study / STEP2_DIR, False)
    make_inputs(study, True)
    result = run_step(study)
    assert result.returncode != 0 and 'NIFTI_DIR' in result.stderr
    assert not (study / 'bids').exists() and not (study / STEP3_DIR).exists()
    result = run_step(study, study / 'nifti_from_dicom')
    assert result.returncode == 0, result.stderr
    mapping = json.loads((study / 'bids/sub-999S0001/sub-999S0001_mapping.json').read_text())
    assert mapping['Sessions'][0]['Source']['Step2Root'] == str(study / 'nifti_from_dicom')


@pytest.mark.parametrize('problem', ['interrupted', 'corrupted'])
def test_failed_copy_never_publishes_or_changes_inputs(tmp_path, monkeypatch, problem):
    from importlib import import_module

    source = import_module('🔴03-bids.code.internal._02_25_original_to_bids')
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
    assert not (target / 'dataset_description.json').exists()
    assert not (target / 'participants.tsv').exists() and not (target / 'task-rest_bold.json').exists()
    assert not (target / 'bids').exists()
    assert not (target / 'sourcedata').exists()
    assert not (study / 'metadata/current.json').exists()
    assert not (study / 'metadata/bids_path_mapping.json').exists()
    for path in target.glob('sub-*/sub-*_mapping.json'):
        session, = json.loads(path.read_text())['Sessions']
        assert session['BatchID'] == study.name
        for role in ('FMRI', 'T1'):
            scan = session[role]
            for ext in ('.nii.gz', '.json'):
                src = (source / safe_relative(scan['OriginalStem'])).with_suffix(ext)
                dst = (target / safe_relative(scan['BIDSStem'])).with_suffix(ext)
                assert not src.samefile(dst)
                if ext == '.nii.gz':
                    assert src.read_bytes() == dst.read_bytes()
                else:
                    assert hashlib.sha256(src.read_bytes()).hexdigest() == scan['OriginalJSONSHA256']
                    assert hashlib.sha256(dst.read_bytes()).hexdigest() == scan['BIDSJSONSHA256']


@pytest.mark.parametrize('after_rename', [False, True])
@pytest.mark.parametrize('interrupt_report', [False, True])
def test_interrupted_publication_preserves_a_consistent_dataset(tmp_path, monkeypatch, after_rename, interrupt_report):
    from importlib import import_module

    source = import_module('🔴03-bids.code.internal._02_25_original_to_bids')
    study = tmp_path / 'study'
    make_inputs(study, False)
    (study / '02-bids').mkdir()
    destination = study / 'bids'
    report = study / 'bids_❌fail'
    if interrupt_report:
        epi = study / '999_S_0001/EPI/999_S_0001_EPI_2021-01-01_I999'
        epi.with_suffix('.json').write_text('{}')
        epi.with_suffix('.nii.gz').write_bytes(b'input')
    originals = snapshot(study)
    rename = Path.rename

    def interrupt(path, target):
        if target == (report if interrupt_report else destination):
            if after_rename:
                rename(path, target)
            raise KeyboardInterrupt
        return rename(path, target)

    monkeypatch.setattr(Path, 'rename', interrupt)
    with pytest.raises(KeyboardInterrupt):
        source.copy_to_bids(study, study, study / 'bids')
    assert not destination.exists() and not report.exists()
    assert not (study / '02-bids/current.json').exists()
    assert snapshot(study) == originals


@pytest.mark.parametrize('layout', ['legacy', 'top-level'])
@pytest.mark.parametrize('status', ['held', 'missing_dicom'])
def test_incomplete_participant_is_excluded_from_bids(tmp_path, layout, status):
    from support.pipeline import _scan_contract as conversion
    from support.pipeline._shared import sha

    study = tmp_path / 'study with spaces'
    source, destination = study / 'Step 2', study / 'Step 3'
    make_inputs(source, False)
    evidence = source / conversion.EVIDENCE
    if layout == 'legacy':
        (evidence / 'series').mkdir(parents=True)
    records, audits = [], []
    for image in sorted(source.glob('*/*/*.nii.gz')):
        ptid, modality, date, token = image.name.removesuffix('.nii.gz').rsplit('_', 3)
        iid = token[1:]
        manifest_hash = 'a' * 64
        if layout == 'legacy':
            manifest = evidence / 'series' / f'{token}.json'
            conversion.save(manifest, dict(image_id=iid, series_uid='1.2.' + iid, instances=['synthetic.dcm']))
            manifest_hash = sha(manifest)
        record = dict(SOURCE_PTID=ptid, MODALITY=modality, STUDY_DATE=date, SOURCE_IMAGE_ID=iid,
                      SERIES_UID='1.2.' + iid, ORIGINAL_NIFTI=str(image.relative_to(source)),
                      NIFTI_SHA256=sha(image), CONVERTED_JSON_SHA256=sha(image.with_suffix('').with_suffix('.json')),
                      DICOM_MANIFEST_SHA256=manifest_hash)
        records.append(record)
        audits.append(dict(IMAGE_ID=iid, PTID=ptid, MRI_STUDY_DATE=date, MODALITY=modality,
                           status='converted', original_nifti=record['ORIGINAL_NIFTI'],
                           SERIES_UID=record['SERIES_UID'], NIFTI_SHA256=record['NIFTI_SHA256'],
                           CONVERTED_JSON_SHA256=record['CONVERTED_JSON_SHA256'],
                           DICOM_MANIFEST_SHA256=manifest_hash))
    audits.append(dict(IMAGE_ID='999', PTID='999_S_0002', MRI_STUDY_DATE='2020-02-03',
                       MODALITY='EPI', status=status, reason='synthetic failure'))
    if layout == 'legacy':
        legacy_audits = [{key: value for key, value in row.items() if key in conversion.AUDIT_FIELDS}
                         for row in audits]
        conversion.write_evidence(evidence, records, legacy_audits, conversion.ORIGINAL_HASH_FIELDS,
                                  conversion.AUDIT_FIELDS, None, None)
    else:
        for row in audits:
            row.update(selection=str(study / 'unavailable-selection.json'), selection_sha256='b' * 64)
        conversion.write_step2_audit(source, audits)
    before = snapshot(source)
    log = tmp_path / 'events.jsonl'
    with log.open('wb') as stream:
        env = dict(os.environ, PYTHONPATH='', ADNI_STEP3_EVENTS_FD=str(stream.fileno()))
        result = subprocess.run([sys.executable, STEP / 'code/02_00_prepare_bids.py', study, source,
                                 '--bids', destination], env=env, pass_fds=(stream.fileno(),),
                                capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    events = [json.loads(line) for line in log.read_text().splitlines()]
    assert [event['kind'] for event in events[-2:]] == ['warning', 'verified']
    assert events[-1]['participants'] == 1 and events[-1]['sessions'] == 1
    assert snapshot(source) == before
    assert (destination / 'sub-999S0001/sub-999S0001_mapping.json').is_file()
    assert not (destination / 'sub-999S0002').exists()
    assert not (study / 'Step 3_failed').exists()
    assert not (study / 'Step 3_fail').exists()
    assert not (study / 'Step 3_❌fail').exists()


def test_dataset_description_only_in_each_checksummed_mapping(tmp_path):
    from support.pipeline._participant_metadata import read_participant

    make_inputs(tmp_path, False)
    result = run_step(tmp_path)
    assert result.returncode == 0, result.stderr
    bids = tmp_path / 'bids'
    assert not (bids / 'dataset_description.json').exists()
    description = dict(Name='ADNI resting-state study', BIDSVersion='1.10.0',
                       DatasetType='raw', GeneratedBy=[{'Name': 'ADNI Image ID conversion'}])
    for participant, *_ in PAIRS:
        folder = bids / ('sub-' + participant.replace('_', ''))
        path = folder / (folder.name + '_mapping.json')
        assert list(folder.glob('*.json')) == [path]
        record = read_participant(path)
        assert record['mapping_version'] == 2 and record['dataset_description'] == description
        assert record['selection'] is None and 'sessions' not in record
        for key in ('record_sha256', 'selection', 'dataset_description', 'mapping_version'):
            path.write_text(json.dumps({k: v for k, v in record.items() if k != key}))
            with pytest.raises(ValueError):
                read_participant(path)
        path.write_text(json.dumps(record))
        (folder / 'subject.json').write_text('{}')
        with pytest.raises(ValueError, match='Conflicting'):
            read_participant(path)


@pytest.mark.parametrize('damage', ['image', 'metadata', 'pair', 'extra', 'record',
                                    'root-description', 'participant-description'])
def test_step3_checks_the_finished_session_before_publication(tmp_path, monkeypatch, damage):
    from importlib import import_module

    source = import_module('🔴03-bids.code.internal._02_25_original_to_bids')
    original = tmp_path / STEP2_DIR
    files = make_inputs(original, False)
    build = source.prepare_layout

    def alter_staged_files(original, dataset, *args):
        records = build(original, dataset, *args)
        scan = next(dataset.glob('sub-*/ses-*/func/*_bold.json'))
        if damage == 'image':
            scan.with_suffix('.nii.gz').write_bytes(b'wrong scan')
        elif damage == 'extra':
            (scan.parent / 'extra.nii.gz').write_bytes(b'wrong scan')
        elif damage == 'record':
            (scan.parents[2] / 'subject.json').write_text('{}')
        elif damage == 'root-description':
            (dataset / 'dataset_description.json').write_text('{}')
        elif damage == 'participant-description':
            from support.pipeline._participant_metadata import selection_digest
            path, = scan.parents[2].glob('*_mapping.json')
            record = json.loads(path.read_text())
            record.pop('record_sha256')
            record['dataset_description']['Name'] = 'Altered'
            record['record_sha256'] = selection_digest(record)
            path.write_text(json.dumps(record))
        else:
            meta = json.loads(scan.read_text())
            meta['Manufacturer' if damage == 'metadata' else 'MatchedT1ImageID'] = '999'
            scan.write_text(json.dumps(meta))
        return records

    monkeypatch.setattr(source, 'prepare_layout', alter_staged_files)
    expected = ('Copy differs|BIDS JSON differs|inventory|Participant record changed|dataset description'
                '|Conflicting Step 3|participant mapping differs')
    with pytest.raises(ValueError, match=expected):
        source.copy_to_bids(tmp_path, original, tmp_path / STEP3_DIR)
    assert snapshot(original) == files
    assert not (tmp_path / STEP3_DIR).exists()
