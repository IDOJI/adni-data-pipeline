"""Exercise the Step 2 command with only its own code and the shared utilities."""
import gzip
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

import nibabel as nib
import numpy as np
import pydicom
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian
import pytest

from support.pipeline._shared import read, sha, write
from support.start._study import STEP2_DIR


def step2_command(tmp_path):
    root = Path(__file__).resolve().parents[2]
    workspace = tmp_path / 'repo' / root.name
    stage = Path('🔴02-dicom-to-nifti/code')
    files = [stage / '02_00_convert_dicom.py', stage / '_02_03_convert_dicom.py',
             Path('support/start/_console.py'), Path('support/start/_events.py'),
             Path('support/start/_study.py'), Path('support/start/_step_paths.py'), Path('support/start/_error_log.py'),
             Path('support/pipeline/_scan_contract.py'), Path('support/pipeline/_shared.py'),
             Path('support/pipeline/_participant_metadata.py')]
    for path in files:
        target = workspace / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / path, target)
    return workspace / files[0]


def synthetic_selection(study, modality, folder_date):
    source = study / 'LONI_download/sourcedata/999_S_9999/series' / f'{folder_date}_09_25_11.0/I100'
    source.mkdir(parents=True)
    # The file timestamp is the following day, independent of the scan folder date.
    dicom = source / 'ADNI_999_S_9999_MR_series_20200102120000_I100.dcm'
    meta = FileMetaDataset()
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    header = FileDataset(str(dicom), {}, file_meta=meta, preamble=bytes(128))
    header.Modality = 'MR'
    header.Rows = header.Columns = 2
    header.NumberOfFrames = 6 if modality == 'EPI' else 2
    header.PatientID = '999_S_9999'
    header.StudyDate = '20200101'
    header.SeriesInstanceUID = '1.2.100'
    header.SOPInstanceUID = '1.2.100.1'
    header.save_as(dicom)

    folder = study / '01-selection/images'
    folder.mkdir(parents=True)
    registry, download = folder / 'registry.csv', folder / 'ids.txt'
    write(registry, [dict(PTID='999_S_9999', MRI_STUDY_DATE='2020-01-01', MODALITY=modality,
                          IMAGE_ID='100', SERIES_UID='1.2.100', PAIR_SELECTED='True',
                          DOWNLOAD_TIER='source_qc_pass')])
    download.write_text('I100\n')
    outputs = {key: dict(path=str(path), sha256=sha(path))
               for key, path in [('candidates', registry), ('download', download)]}
    (folder / '07.run-manifest.json').write_text(json.dumps(dict(
        kind='image_pair_selection_v4', inputs={}, outputs=outputs)))
    return dicom


def prepare_conversion(tmp_path, modality, payload, folder_date):
    study = tmp_path / 'study'
    dicom = synthetic_selection(study, modality, folder_date)
    converter = tmp_path / 'dcm2niix'
    converter.write_text(f'#!{sys.executable}\n' + """import shutil
import sys
from pathlib import Path

if sys.argv[1:] == ['--version']:
    print('v1.0.20240101')
else:
    target = Path(sys.argv[sys.argv.index('-o') + 1])
    for ext in ['.nii.gz', '.json']:
        name = '1.2.100' + ext
        shutil.copyfile(Path(__file__).parent / name, target / name)
""")
    converter.chmod(0o700)
    shape = (2, 2, 2, 3) if modality == 'EPI' else (2, 2, 2)
    nib.save(nib.Nifti1Image(np.zeros(shape, dtype=np.int16), np.eye(4)), tmp_path / '1.2.100.nii.gz')
    (tmp_path / '1.2.100.json').write_bytes(payload)
    return study, dicom


def run_conversion(tmp_path, modality, payload, folder_date='2020-01-01'):
    study, dicom = prepare_conversion(tmp_path, modality, payload, folder_date)
    command = step2_command(tmp_path)
    result = subprocess.run([sys.executable, '-I', '-B', command, study], cwd=tmp_path,
                            env={'PATH': str(tmp_path)}, capture_output=True, text=True)
    return result, dicom, study / STEP2_DIR


@pytest.mark.parametrize('modality,payload', [
    ('EPI', b'{\r\n\t"RepetitionTime": 2.00, "Manufacturer": "Test"\r\n}\r\n'),
    ('T1', b' { "Manufacturer" : "Test" } '),
])
def test_step2_preserves_sidecar_and_provenance(tmp_path, modality, payload):
    result, dicom, output = run_conversion(tmp_path, modality, payload)
    assert result.returncode == 0, result.stderr
    assert {p.name for p in output.iterdir()} == {'999_S_9999', 'conversion-audit.tsv'}
    row, = read(output / 'conversion-audit.tsv')
    stem = f'999_S_9999/{modality}/999_S_9999_{modality}_2020-01-01_I100'
    assert row['original_nifti'] == stem + '.nii.gz'
    assert row['MRI_STUDY_DATE'] == '2020-01-01'
    assert (output / (stem + '.json')).read_bytes() == payload
    assert row['CONVERTED_JSON_SHA256'] == sha(tmp_path / '1.2.100.json')
    assert row['NIFTI_SHA256'] == sha(output / row['original_nifti'])
    assert {str(p.relative_to(output)) for p in output.rglob('*') if p.is_file()} == {
        'conversion-audit.tsv', '999_S_9999/999_S_9999_conversion.json', stem + '.nii.gz', stem + '.json'}
    record = json.loads((output / '999_S_9999/999_S_9999_conversion.json').read_text())
    assert record['subject'] == '999_S_9999' and record['step'] == 'Step02'
    check = record['conversion_checks']['100']
    assert check['instances'] == 1
    assert check['nifti_shape'] == ([2, 2, 2, 3] if modality == 'EPI' else [2, 2, 2])
    assert check['dicom']['frames'] == (6 if modality == 'EPI' else 2)
    assert record['files_sha256'][stem.split('/', 1)[1] + '.json'] == row['CONVERTED_JSON_SHA256']
    source = dict(image_id='100', source_dir=str(dicom.parent), series_uid='1.2.100',
                  options=json.loads(row['options']),
                  instances=[dict(file=dicom.name, sop_instance_uid='1.2.100.1', sha256=sha(dicom))])
    assert row['DICOM_MANIFEST_SHA256'] == hashlib.sha256((json.dumps(source, indent=2) + '\n').encode()).hexdigest()
    assert not (output.parent / '02-bids').exists()
    assert not (output.parent / 'metadata/nifti.json').exists()
    assert row['selection_sha256'] == sha(Path(row['selection']))
    assert row['dcm2niix_version'] == 'v1.0.20240101'
    assert result.stdout == f'Converted 1/1 Image IDs. See {output}/conversion-audit.tsv\n'
    assert not (output.parent / (STEP2_DIR + '_❌fail')).exists()


@pytest.mark.parametrize('scenario', ['converted', 'held', 'altered audit'])
def test_step2_terminal_distinguishes_checked_from_converted(tmp_path, monkeypatch, capsys, scenario):
    pytest.importorskip('rich')
    from importlib import import_module
    cli = import_module('🔴02-dicom-to-nifti.code.02_00_convert_dicom')
    payload = b'{"RepetitionTime": 0}' if scenario == 'held' else b'{"RepetitionTime": 2}'
    study, _ = prepare_conversion(tmp_path, 'EPI', payload, '2020-01-01')
    output = study / STEP2_DIR
    audit = output / 'conversion-audit.tsv'
    monkeypatch.setenv('PATH', str(tmp_path))
    monkeypatch.setenv('TERM', 'xterm-256color')
    monkeypatch.setattr(sys.stdout, 'isatty', lambda: True)
    monkeypatch.setattr(sys, 'argv', [cli.__file__, str(study), str(output)])
    if scenario == 'altered audit':
        source = import_module('🔴02-dicom-to-nifti.code._02_03_convert_dicom')
        convert = source.convert

        def change_id_after_publication(*args, **kwargs):
            counts = convert(*args, **kwargs)
            audit.write_bytes(audit.read_bytes().replace(b'100\t', b'101\t', 1))
            return counts

        monkeypatch.setattr(source, 'convert', change_id_after_publication)
    if scenario == 'converted':
        cli.main()
    else:
        with pytest.raises(SystemExit) as exc:
            cli.main()
        assert exc.value.code == 1
    result = capsys.readouterr()
    text = result.out
    assert 'ADNI Pipeline | Step 02' in text and 'DICOM to NIfTI' in text
    assert '1/1 Image IDs (100%)' in text
    assert re.search(r'Participants +1\b', text) and re.search(r'Acquisitions +1\b', text)
    if scenario == 'converted':
        assert text.index('1/1 Image IDs (100%)') < text.index('Conversion audit verified') < text.index('Success')
        assert 'Saved to' in text and re.search(r'Errors +0\b', text)
    else:
        assert 'Failed' in text and 'Conversion audit verified' not in text
        assert 'Success' not in text and 'Saved to' not in text
    if scenario == 'held':
        assert 'Converted 0/1' in text and 'Held 1' in text
        assert 'held or missing' in result.err
    if scenario == 'altered audit':
        assert 'recorded checksum' in result.err
    else:
        assert str(audit) in text


@pytest.mark.parametrize('failure', ['missing', 'converter'])
def test_step2_reports_unpaired_failures_beside_the_audit_folder(tmp_path, failure):
    from openpyxl import load_workbook
    from support.pipeline._scan_contract import step2_records
    study, dicom = prepare_conversion(tmp_path, 'EPI', b'{"RepetitionTime": 2}', '2020-01-01')
    if failure == 'missing':
        dicom.parent.rename(dicom.parent.with_name('not-downloaded'))
    else:
        converter = tmp_path / 'dcm2niix'
        converter.write_text(converter.read_text().replace('    target =', "    sys.exit('Error: test failure')\n    target ="))
    result = subprocess.run([sys.executable, '-I', '-B', step2_command(tmp_path), study], cwd=tmp_path,
                            env={'PATH': str(tmp_path)}, capture_output=True, text=True)
    assert result.returncode == 1
    output = study / STEP2_DIR
    assert list(output.iterdir()) == [output / 'conversion-audit.tsv']
    row, = read(output / 'conversion-audit.tsv')
    assert row['status'] == ('missing_dicom' if failure == 'missing' else 'held')
    if failure == 'converter':
        assert 'test failure' in row['reason']
    report = study / (STEP2_DIR + '_❌fail') / 'failed_scans.xlsx'
    assert str(report) in result.stderr
    header, error = load_workbook(report).active.values
    assert header == ('Subject ID', 'EPI Image ID', 'T1 Image ID', 'Error Message')
    assert error[:3] == ('999_S_9999', 'I100', None)
    assert row['reason'] in error[3]
    with pytest.raises(ValueError, match='held or missing'):
        step2_records(output)


@pytest.mark.parametrize('payload,folder_date,reason', [
    (b'{"RepetitionTime": 0}', '2020-01-01', 'repetition time'),
    (b'{"RepetitionTime": 2, "ImageID": "101"}', '2020-01-01', 'Image ID'),
    (b'{"RepetitionTime": 2}', '2020-01-02', 'acquisition date'),
    (b'{', '2020-01-01', 'Invalid converter sidecar JSON'),
    (b'{"RepetitionTime": 2, "EchoTime": NaN}', '2020-01-01', 'Invalid converter sidecar JSON'),
])
def test_step2_holds_invalid_sources_without_handoff(tmp_path, payload, folder_date, reason):
    result, _, output = run_conversion(tmp_path, 'EPI', payload, folder_date)
    assert result.returncode == 1, result.stderr
    row, = read(output / 'conversion-audit.tsv')
    assert row['status'] == 'held'
    assert reason in row['reason']
    assert list(output.iterdir()) == [output / 'conversion-audit.tsv']
    assert not row['NIFTI_SHA256'] and not row['DICOM_MANIFEST_SHA256']
    assert not (output.parent / 'metadata/nifti.json').exists()


@pytest.mark.parametrize('problem,reason', [
    ('frames', 'DICOM frames'), ('dimensions', 'DICOM frames'),
    ('volume_count', 'temporal positions'), ('mosaic', 'mosaic count'),
    ('short_payload', 'payload'), ('bad_crc', 'payload'), ('source_changed', 'changed during conversion'),
])
def test_step2_holds_mismatched_conversion(tmp_path, problem, reason):
    study, dicom = prepare_conversion(tmp_path, 'EPI', b'{"RepetitionTime": 2}', '2020-01-01')
    image = tmp_path / '1.2.100.nii.gz'
    if problem == 'short_payload':
        image.write_bytes(gzip.compress(gzip.decompress(image.read_bytes())[:-2]))
    elif problem == 'bad_crc':
        data = bytearray(image.read_bytes())
        data[-8] ^= 1
        image.write_bytes(data)
    elif problem == 'source_changed':
        converter = tmp_path / 'dcm2niix'
        with converter.open('a') as script:
            script.write(f"    Path({str(dicom)!r}).write_bytes(b'changed')\n")
    else:
        header = pydicom.dcmread(dicom)
        if problem == 'frames':
            header.NumberOfFrames = 9
        elif problem == 'dimensions':
            header.Rows, header.Columns = 1, 4  # Same pixel count, different matrix.
        elif problem == 'volume_count':
            header.NumberOfTemporalPositions = 2
        elif problem == 'mosaic':
            header.ImageType = ['ORIGINAL', 'PRIMARY', 'MOSAIC']
        header.save_as(dicom)
    result = subprocess.run([sys.executable, '-I', '-B', step2_command(tmp_path), study], cwd=tmp_path,
                            env={'PATH': str(tmp_path)}, capture_output=True, text=True)
    assert result.returncode == 1, result.stderr
    output = study / STEP2_DIR
    row, = read(output / 'conversion-audit.tsv')
    assert row['status'] == 'held' and reason in row['reason']
    assert not list(output.rglob('*.nii.gz'))
    assert (study / (STEP2_DIR + '_❌fail') / 'failed_scans.xlsx').is_file()


def test_step2_checks_mosaic_volumes_without_counting_padded_tiles(tmp_path):
    study, dicom = prepare_conversion(tmp_path, 'EPI', b'{"RepetitionTime": 2}', '2020-01-01')
    header = pydicom.dcmread(dicom)
    header.ImageType = ['ORIGINAL', 'PRIMARY', 'MOSAIC']
    header.Rows = header.Columns = 4
    header.NumberOfFrames = header.NumberOfTemporalPositions = 3
    header.save_as(dicom)
    result = subprocess.run([sys.executable, '-I', '-B', step2_command(tmp_path), study], cwd=tmp_path,
                            env={'PATH': str(tmp_path)}, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    record = json.loads((study / STEP2_DIR / '999_S_9999/999_S_9999_conversion.json').read_text())
    assert record['conversion_checks']['100']['dicom']['mosaic'] is True
