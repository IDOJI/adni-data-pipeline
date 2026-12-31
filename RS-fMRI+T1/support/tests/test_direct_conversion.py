"""Source identity and acquisition preservation for direct ADNI DICOM conversion."""
from importlib import import_module
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import nibabel as nib
import numpy as np
import pydicom
from pydicom.dataset import Dataset, FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, MRImageStorage
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'support/pipeline'))
from support.pipeline._shared import proof_files, read, sha, write
from support.start._study import STEP2_DIR, STEP3_DIR
from legacy.migration.code import _02_03_convert_dicom as direct
from support.pipeline._scan_contract import bids_sidecar
from support.pipeline._participant_metadata import read_subject
metadata = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code.internal.metadata._02_29_prepare_metadata')
phase_axis = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code.internal.metadata._02_27_restore_phase_encoding').phase_axis


@pytest.mark.parametrize('sign,direction,expected', [(1, 'AP', 'j-'), (-1, 'PA', 'j-'), (-1, 'AP', 'j')])
def test_mayo_direction_follows_nifti_voxel_polarity(tmp_path, sign, direction, expected):
    nii = tmp_path / 'bold.nii.gz'
    image = nib.Nifti1Image(np.zeros((2, 2, 2, 2), dtype=np.int16), np.diag([1, sign, 1, 1]))
    image.header.set_dim_info(phase=1)
    nib.save(image, nii)
    assert phase_axis(nii, {'PhaseEncodingAxis': 'j'}, direction) == expected
    with pytest.raises(ValueError, match='phase-encoding axis'):
        phase_axis(nii, {'PhaseEncodingAxis': 'i'}, direction)


def test_archived_padded_uid_requires_exact_selection_identity(tmp_path):
    nii = tmp_path / 'bold.nii.gz'
    nib.save(nib.Nifti1Image(np.zeros((2, 2, 2, 2), dtype=np.int16), np.eye(4)), nii)
    meta = dict(SeriesInstanceUID='1.2.0200', RepetitionTime=2)
    row = dict(PTID='999_S_9999', MODALITY='EPI', IMAGE_ID='200', SERIES_UID=meta['SeriesInstanceUID'])
    assert bids_sidecar(nii, meta, row, external=True)['SeriesInstanceUID'] == '1.2.0200'
    for unverified in (None, '1.2.200'):
        with pytest.raises(ValueError, match='Invalid Original sidecar series UID'):
            bids_sidecar(nii, meta, {**row, 'SERIES_UID': unverified}, external=True)


def source(root, iid='200', participant='999_S_9999', label=None, volumes=None, **overrides):
    """Write classic, uncompressed MR DICOM with known pixel values in each volume."""
    epi = iid != '100'
    path = root / participant / (label or 'series') / '2020-01-01_12_00' / ('I' + iid)
    path.mkdir(parents=True)
    for volume in range(volumes if volumes is not None else (3 if epi else 1)):
        for z in range(4):
            n = 4 * volume + z + 1
            uid = f'1.2.{iid}.{n}'
            meta = FileMetaDataset()
            meta.TransferSyntaxUID = ExplicitVRLittleEndian
            meta.MediaStorageSOPClassUID = MRImageStorage
            meta.MediaStorageSOPInstanceUID = uid
            f = path / f'{n:04d}_I{iid}.dcm'
            ds = FileDataset(str(f), Dataset(), file_meta=meta, preamble=bytes(128))
            attrs = dict(SOPInstanceUID=uid, SOPClassUID=MRImageStorage, SeriesInstanceUID='1.2.' + iid,
                         StudyInstanceUID='1.2.777', FrameOfReferenceUID='1.2.777.1',
                         Modality='MR', Manufacturer='SIEMENS', MagneticFieldStrength=3.0,
                         SeriesDescription='Resting State fMRI' if epi else 'MPRAGE', SeriesNumber=int(iid),
                         PatientID=participant, PatientName='Synthetic', StudyDate='20200101',
                         AcquisitionDate='20200101', AcquisitionTime=f'1200{volume * 2:02d}',
                         InstanceNumber=n, AcquisitionNumber=volume + 1, SequenceName='epfid2d' if epi else 'mprage',
                         RepetitionTime=2000.0, EchoTime=30.0, FlipAngle=70.0, MRAcquisitionType='2D' if epi else '3D',
                         ImageType=['ORIGINAL','PRIMARY','M'], SamplesPerPixel=1, PhotometricInterpretation='MONOCHROME2',
                         BitsAllocated=16, BitsStored=16, HighBit=15, PixelRepresentation=0,
                         Rows=16, Columns=16, PixelSpacing=[2.,2.], SliceThickness=3., SpacingBetweenSlices=3.,
                         ImageOrientationPatient=[1.,0.,0.,0.,1.,0.], ImagePositionPatient=[0.,0.,z*3.],
                         InPlanePhaseEncodingDirection='COL')
            for key, value in {**attrs, **overrides}.items():
                setattr(ds, key, value)
            ds.PixelData = np.full((ds.Rows, ds.Columns), n, dtype='<u2').tobytes()
            ds.save_as(f)
    return path


def setup_selection(base, ids=('100','200','201')):
    folder = base / 'selection'
    folder.mkdir()
    rows = [dict(PTID='999_S_9999', MRI_STUDY_DATE='2020-01-01', IMAGE_ID=iid, SERIES_UID='1.2.' + iid,
                 MODALITY='T1' if iid == '100' else 'EPI', DOWNLOAD_TIER='source_qc_pass') for iid in ids]
    registry = folder / 'registry.csv'
    write(registry, rows)
    download = folder / 'ids.txt'
    download.write_text(''.join('I' + i + '\n' for i in ids))
    receipt = folder / 'selection.json'
    receipt.write_text(json.dumps(dict(inputs={}, outputs={k: dict(path=str(p),sha256=sha(p))
                            for k,p in [('download',download),('candidates',registry)]})))
    return receipt


@pytest.mark.skipif(not shutil.which('dcm2niix'), reason='dcm2niix executable required')
def test_real_converter_repeat_acquisitions(tmp_path):
    receipt = setup_selection(tmp_path)
    dicom, dataset = tmp_path / 'download', tmp_path / 'rawdata'
    source(dicom, '100')
    source(dicom / '200' / 'batch A', '200')
    scan = source(dicom / 'batch B/IDA/ADNI', '201', label='visit/MRI/series')
    download = scan.parent / 'DICOM'
    download.mkdir()
    scan.rename(download / scan.name)
    source(dicom, '999')
    assert direct.convert(receipt, dicom, dataset) == (3,3)
    evidence = read(metadata.verify_conversion(dataset, receipt))
    assert [r['SOURCE_IMAGE_ID'] for r in evidence if r['MODALITY'] == 'EPI'] == ['200','201']
    for row in evidence:
        nii = dataset / row['BIDS_NIFTI']
        meta = json.loads(nii.with_suffix('').with_suffix('.json').read_text())
        assert meta['ImageID'] == row['SOURCE_IMAGE_ID'] and meta['SeriesInstanceUID'] == row['SERIES_UID']
        assert row['NIFTI_SHA256'] == sha(nii)
        assert 'PatientName' not in meta and 'PatientID' not in meta
        arr = np.asarray(nib.load(nii).dataobj)
        if row['MODALITY'] == 'EPI':
            assert meta['TaskName'] == 'rest' and arr.shape == (16,16,4,3)
            assert sorted(set(arr.ravel())) == list(range(1,13))
    assert len(list(dataset.glob('sub-*/ses-*/func/*_run-0?_bold.nii.gz'))) == 2


@pytest.mark.skipif(not shutil.which('dcm2niix'), reason='dcm2niix executable required')
@pytest.mark.parametrize('participant_root', [False, True])
def test_nifti_step_from_downloaded_dicom(tmp_path, participant_root):
    study = tmp_path / 'study'
    study.mkdir()
    receipt = setup_selection(study)
    stage_receipt = study / '01-selection/images/07.run-manifest.json'
    stage_receipt.parent.mkdir(parents=True)
    receipt.rename(stage_receipt)
    dicom = study / ('LONI_download/sourcedata' if participant_root else '02-sourcedata')
    for iid in ('100', '200', '201', '999'):
        source(dicom, iid)
    source_hashes = {path: sha(path) for path in dicom.rglob('*.dcm')}
    command = Path(__file__).resolve().parents[2] / '🔴02-dicom-to-nifti/code/02_00_convert_dicom.py'
    path_args = ['chosen NIfTI folder'] if participant_root else []
    args = [sys.executable, command, study, *path_args]
    if participant_root:
        args.extend(['--dicom', str(dicom / '999_S_9999')])
    result = subprocess.run(args, cwd=tmp_path, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr

    original = tmp_path / 'chosen NIfTI folder' if participant_root else study / STEP2_DIR
    expected_images = {}
    step2_records = {row['IMAGE_ID']: row for row in read(original / 'conversion-audit.tsv')}
    assert set(step2_records) == {'100', '200', '201'}
    for iid, modality in [('100', 'T1'), ('200', 'EPI'), ('201', 'EPI')]:
        participant = '999_S_9999'
        stem = original / participant / modality / f'{participant}_{modality}_2020-01-01_I{iid}'
        nii = stem.with_suffix('.nii.gz')
        expected_images[iid] = nii
        values = np.asarray(nib.load(nii).dataobj)
        shape = (16, 16, 4) if modality == 'T1' else (16, 16, 4, 3)
        assert values.shape == shape
        assert sorted(set(values.ravel())) == list(range(1, 5 if modality == 'T1' else 13))
        sidecar = stem.with_suffix('.json')
        meta = json.loads(sidecar.read_text())
        record = step2_records[iid]
        assert record['SERIES_UID'] == '1.2.' + iid
        assert record['original_nifti'] == str(nii.relative_to(original))
        assert record['NIFTI_SHA256'] == sha(nii) and record['CONVERTED_JSON_SHA256'] == sha(sidecar)
        # Compare with dcm2niix itself, including any metadata emitted by this version.
        assert len(record['DICOM_MANIFEST_SHA256']) == 64
        source_dir, = json.loads(record['dicom_source_dirs'])
        reference = tmp_path / ('reference-' + iid)
        reference.mkdir()
        subprocess.run(['dcm2niix', *json.loads(record['options']), '-o', reference, source_dir],
                       capture_output=True, check=True)
        raw, = reference.glob('*.json')
        assert sidecar.read_bytes() == raw.read_bytes()
        assert meta.get('SeriesInstanceUID', record['SERIES_UID']) == record['SERIES_UID']
        assert 'PatientName' not in meta and 'PatientID' not in meta
    assert set(original.rglob('*.nii.gz')) == set(expected_images.values())
    assert {path: sha(path) for path in dicom.rglob('*.dcm')} == source_hashes

    # A historical receipt needs explicit date-based conversion. No DICOMs are needed here.
    dicom.rename(dicom.with_name('archived-download'))
    historical = Path(__file__).resolve().parents[2] / 'legacy/migration/code/convert_date_sessions.py'
    convert = [sys.executable, historical, original, '--selection', stage_receipt]
    env = dict(os.environ, PATH=str(tmp_path))
    result = subprocess.run([*convert, study / '02-bids/rawdata'], cwd=tmp_path, env=env, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    bids = study / '02-bids/rawdata'
    records = read(metadata.verify_conversion(bids, stage_receipt))
    assert {row['SOURCE_IMAGE_ID'] for row in records} == set(expected_images)
    for row in records:
        original_image = expected_images[row['SOURCE_IMAGE_ID']]
        bids_image = bids / row['BIDS_NIFTI']
        assert sha(bids_image) == sha(original_image)
        bids_sidecar = bids_image.with_suffix('').with_suffix('.json')
        original_sidecar = original_image.with_suffix('').with_suffix('.json')
        # Historical date-based conversion still adds its own identity and task fields.
        expected = dict(json.loads(original_sidecar.read_text()), ImageID=row['SOURCE_IMAGE_ID'],
                        SeriesInstanceUID=row['SERIES_UID'])
        if row['MODALITY'] == 'EPI':
            expected['TaskName'] = 'rest'
        assert json.loads(bids_sidecar.read_text()) == expected
        assert row['ORIGINAL_JSON_SHA256'] == sha(original_sidecar)
        assert row['CONVERTED_JSON_SHA256'] == sha(bids_sidecar)

    # A second invocation must preserve an existing file at an output path.
    dicom.with_name('archived-download').rename(dicom)
    existing = expected_images['200'].with_suffix('').with_suffix('.json')
    existing.write_text('private review')
    result = subprocess.run(args, cwd=tmp_path, text=True, capture_output=True)
    assert result.returncode != 0
    assert existing.read_text() == 'private review'

    # A revised destination cannot make a changed NIfTI sidecar valid.
    revised = study / '02-bids/revised-rawdata'
    result = subprocess.run([*convert, revised], cwd=tmp_path, env=env, text=True, capture_output=True)
    assert result.returncode != 0
    assert not revised.exists()


@pytest.mark.parametrize('failure', [
    'missing', 'duplicate', 'wrong_uid', 'mixed', 'wrong_patient', 'wrong_date', 'wrong_file_id',
    'wrong_folder_patient', 'wrong_folder_date', 'ambiguous_folder_patient', 'ambiguous_folder_date',
    'no_participant', 'no_date', 'nested_image_id',
])
def test_bad_source_never_reaches_converter(tmp_path, monkeypatch, failure):
    receipt = setup_selection(tmp_path, ('200',))
    dicom, dataset = tmp_path / 'dicom', tmp_path / 'raw'
    dicom.mkdir()
    if failure != 'missing':
        change = {'wrong_uid':dict(SeriesInstanceUID='1.2.888'), 'wrong_patient':dict(PatientID='998_S_9999'),
                  'wrong_date':dict(AcquisitionDate='20200102')}.get(failure, {})
        original = source(dicom, **change)
        if failure == 'duplicate':
            source(dicom / 'another download/ADNI', label='second')
        elif failure == 'no_participant':
            (dicom / '999_S_9999').rename(dicom / 'delivery')
        elif failure == 'no_date':
            original.parent.rename(original.parent.with_name('visit'))
        elif failure == 'nested_image_id':
            (original / 'I199').mkdir()
        elif failure == 'wrong_folder_patient':
            participant = dicom / '999_S_9999'
            participant.rename(participant.with_name('998_S_9998'))
        elif failure == 'wrong_folder_date':
            original.parent.rename(original.parent.with_name('2020-02-01_12_00'))
        elif failure in ('ambiguous_folder_patient', 'ambiguous_folder_date'):
            conflicting = '998_S_9998' if failure == 'ambiguous_folder_patient' else '2020-02-01_12_00'
            nested = original.parent / conflicting
            nested.mkdir()
            original.rename(nested / original.name)
        elif failure == 'mixed':
            f = next(original.glob('*.dcm'))
            ds = pydicom.dcmread(f)
            ds.SeriesInstanceUID = '1.2.888'
            ds.save_as(f)
        elif failure == 'wrong_file_id':
            f = next(original.glob('*.dcm'))
            f.rename(f.with_name('wrong_I888.dcm'))
    monkeypatch.setattr(direct.shutil, 'which', lambda name: 'dcm2niix')
    def version(argv, **kwargs):
        assert argv == ['dcm2niix','--version']
        return SimpleNamespace(stdout='v1.0.20240202')
    monkeypatch.setattr(direct.subprocess, 'run', version)
    assert direct.convert(receipt, dicom, dataset) == (0,1)
    row, = read(dataset / direct.EVIDENCE / 'conversion-audit.tsv')
    assert row['reason'] and row['status'] == ('missing_dicom' if failure == 'missing' else 'held')
    assert json.loads(row['dicom_source_dirs']) == sorted(str(p) for p in dicom.rglob('I200'))
    assert not list(dataset.glob('sub-*'))


@pytest.mark.skipif(not shutil.which('dcm2niix'), reason='dcm2niix executable required')
def test_partial_and_split_conversion_keeps_only_verified_outputs(tmp_path, monkeypatch):
    receipt = setup_selection(tmp_path)
    dicom, dataset = tmp_path / 'download', tmp_path / 'rawdata'
    source(dicom, '100')
    source(dicom, '201')
    run = direct.subprocess.run

    def split_one_series(argv, **kwargs):
        result = run(argv, **kwargs)
        if '-o' in argv:
            products = Path(argv[argv.index('-o') + 1])
            first = products / '1.2.201.nii.gz'
            if first.is_file():
                shutil.copyfile(first, products / '1.2.201_e2.nii.gz')
        return result

    monkeypatch.setattr(direct.subprocess, 'run', split_one_series)
    assert direct.convert(receipt, dicom, dataset) == (1, 3)
    audit = read(dataset / direct.EVIDENCE / 'conversion-audit.tsv')
    assert {r['IMAGE_ID']: r['status'] for r in audit} == {
        '100': 'converted', '200': 'missing_dicom', '201': 'held'}
    assert 'split' in next(r['reason'] for r in audit if r['IMAGE_ID'] == '201')
    assert not list(dataset.glob('sub-*/ses-*/func/*.nii.gz'))
    evidence, = read(metadata.verify_conversion(dataset, receipt))
    assert evidence['SOURCE_IMAGE_ID'] == '100'
    sidecar = (dataset / evidence['BIDS_NIFTI']).with_suffix('').with_suffix('.json')
    original = sidecar.read_text()
    sidecar.write_text(json.dumps(dict(json.loads(original), ImageID='201')))
    with pytest.raises(ValueError, match='changed at the recorded BIDS path'):
        metadata.verify_conversion(dataset, receipt)
    sidecar.write_text(original)
    (dataset / direct.EVIDENCE / 'series/I100.json').write_text('{}')
    with pytest.raises(ValueError, match='DICOM source evidence changed'):
        metadata.verify_conversion(dataset, receipt)


def test_recorded_pairs_preserve_cross_date_selection():
    from importlib import import_module
    bids = import_module('🔴03-bids.code.internal._02_25_original_to_bids')
    rows = [dict(PTID='999_S_9999', MODALITY=kind, IMAGE_ID=iid, MRI_STUDY_DATE='2020-01-' + day)
            for kind, iid, day in [('EPI', '200', '01'), ('EPI', '201', '02'),
                                   ('T1', '100', '03'), ('T1', '101', '04')]]
    selected = dict(images=rows, pairs=[dict(epi_image_id='I200', t1_image_id='I101'),
                                        dict(epi_image_id='I201', t1_image_id='I100')])
    pairs = bids.recorded_pairs(rows, selected)
    assert [(e['IMAGE_ID'], t['IMAGE_ID']) for e, t in pairs] == [('200', '101'), ('201', '100')]
    with pytest.raises(ValueError, match='differ from the verified selection'):
        bids.recorded_pairs(rows[:-1], selected)


def mapped_selection(base):
    from support.pipeline._scan_contract import pair_session_id
    receipt = setup_selection(base)
    proof = json.loads(receipt.read_text())
    outputs = proof['outputs']
    registry = Path(outputs['candidates']['path'])
    rows = read(registry)
    for r in rows:
        r['PAIR_SELECTED'] = 'True'
        if r['MODALITY'] == 'T1':
            r['MRI_STUDY_DATE'] = '2019-12-30'
    rows.append({**rows[-1], 'IMAGE_ID': '901', 'SERIES_UID': '1.2.901', 'PAIR_SELECTED': 'False'})
    write(registry, rows)
    outputs['candidates']['sha256'] = sha(registry)
    mapping = base / 'metadata/bids_session_mapping.tsv'
    mapping.parent.mkdir()
    write(mapping, [dict(subject_id='999_S_9999', bids_subject_id='sub-999S9999',
                         bids_session_id=pair_session_id(iid, '100'), epi_image_id='I' + iid, t1_image_id='I100',
                         epi_date='2020-01-01', t1_date='2019-12-30', interval_days=-2,
                         epi_visit='v1', t1_visit='v1') for iid in ('200', '201')])
    outputs['mapping'] = dict(path=str(mapping), sha256=sha(mapping))
    selected = base / '01-selection/images/07.run-manifest.json'
    selected.parent.mkdir(parents=True)
    selected.write_text(json.dumps({**proof, 'kind': 'image_pair_selection_v4'}))
    return selected


@pytest.mark.skipif(not shutil.which('dcm2niix'), reason='dcm2niix executable required')
@pytest.mark.parametrize('complete', [True, False])
def test_failed_pairs_without_participant_folder(tmp_path, complete):
    from openpyxl import load_workbook

    receipt = mapped_selection(tmp_path)
    proof = json.loads(receipt.read_text())
    outputs = proof['outputs']
    registry, mapping, download = (Path(outputs[key]['path']) for key in ('candidates', 'mapping', 'download'))
    images, pairs = read(registry), read(mapping)
    missing = {'100': '300', '200': '400', '201': '401'}
    for row in list(images):
        if row['IMAGE_ID'] in missing:
            iid = missing[row['IMAGE_ID']]
            images.append(dict(row, PTID='999_S_0002', IMAGE_ID=iid, SERIES_UID='1.2.' + iid))
    for pair in list(pairs):
        epi = 'I' + missing[pair['epi_image_id'][1:]]
        pairs.append(dict(pair, subject_id='999_S_0002', bids_subject_id='sub-999S0002',
                          epi_image_id=epi, t1_image_id='I300', bids_session_id=f'ses-EPI{epi}T1I300'))
    write(registry, images)
    write(mapping, pairs)
    download.write_text(download.read_text() + 'I300\nI400\nI401\n')
    for item in outputs.values():
        item['sha256'] = sha(item['path'])
    receipt.write_text(json.dumps(proof))
    dicom = tmp_path / 'LONI_download/sourcedata'
    if complete:
        t1 = source(dicom, '100', StudyDate='20191230', AcquisitionDate='20191230')
        t1.parent.rename(t1.parent.with_name('2019-12-30_12_31_36.0'))
        source(dicom, '200')
        source(dicom, '201')
    else:
        source(dicom, '901')
    root = Path(__file__).resolve().parents[2]
    original, dataset = tmp_path / 'Step02', tmp_path / 'Step03'
    result = subprocess.run([sys.executable, root / '🔴02-dicom-to-nifti/code/02_00_convert_dicom.py',
                             tmp_path, original], capture_output=True, text=True)
    assert result.returncode == 1 and 'held or missing' in result.stderr
    assert not (original / '999_S_0002').exists()
    report_dir = tmp_path / 'Step02_❌fail'
    report = report_dir / 'failed_scans.xlsx'
    assert (report_dir / 'pipeline_errors.xlsx').is_file()
    assert len(list((report_dir / '999_S_0002').glob('*.json'))) == 1
    workbook = load_workbook(report, read_only=True, data_only=True)
    try:
        rows = list(workbook.active.values)
    finally:
        workbook.close()
    assert rows[0] == ('Subject ID', 'EPI Image ID', 'T1 Image ID', 'Error Message')
    rows = rows[1:]
    assert len(rows) == (2 if complete else 4)
    assert [r[:3] for r in rows if r[0] == '999_S_0002'] == [
        ('999_S_0002', 'I400', 'I300'), ('999_S_0002', 'I401', 'I300')]
    assert all('EPI (missing_dicom)' in r[3] and 'T1 (missing_dicom)' in r[3] for r in rows)
    saved = report.read_bytes()
    command = [sys.executable, root / '🔴03-bids/code/02_00_prepare_bids.py', tmp_path, original, '--bids', dataset]
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode == (0 if complete else 1), result.stderr
    assert dataset.exists() == complete
    if complete:
        assert not (dataset / 'sub-999S0002').exists()
        assert len(metadata._evidence_rows(metadata.verify_conversion(dataset, receipt))) == 4
    assert (tmp_path / 'Step03_❌fail/pipeline_errors.xlsx').exists() == (not complete)
    assert not (tmp_path / 'Step03_fail').exists()
    assert not (tmp_path / 'Step03_failed').exists()
    assert report.read_bytes() == saved
    assert subprocess.run(command, capture_output=True).returncode != 0
    assert report.read_bytes() == saved


@pytest.mark.skipif(not shutil.which('dcm2niix'), reason='dcm2niix executable required')
@pytest.mark.parametrize('direct_dicom, custom_folders', [(True, False), (False, False), (False, True)])
def test_v4_pair_layout_preserves_cross_date_and_reused_t1(tmp_path, direct_dicom, custom_folders):
    receipt = mapped_selection(tmp_path)
    dicom = tmp_path / 'downloads/batch A/ADNI'
    t1 = source(dicom, '100', StudyDate='20191230', AcquisitionDate='20191230')
    t1.parent.rename(t1.parent.with_name('2019-12-30_12_31_36.0'))
    for iid in ('200', '201', '901'):
        source(dicom, iid)
    command = Path(__file__).resolve().parents[2] / '🔴03-bids/code/02_00_prepare_bids.py'
    args = [sys.executable, str(command), str(tmp_path)]
    dataset = tmp_path / ('bids' if direct_dicom else STEP3_DIR)
    if direct_dicom:
        assert direct.convert(receipt, dicom, tmp_path / 'bids') == (3, 3)
    else:
        step2 = Path(__file__).resolve().parents[2] / '🔴02-dicom-to-nifti/code/02_00_convert_dicom.py'
        step2_args = [sys.executable, step2, tmp_path]
        output = tmp_path / STEP2_DIR
        if custom_folders:
            output = tmp_path / 'Converted scans'
            dataset = tmp_path / 'BIDS sessions'
            step2_args.append(output)
            # The verified cross-date pairs take precedence over a same-day fallback.
            args.extend([output, '--bids', dataset, '--max-pair-days', '0'])
            # Retain a previous folder while selecting the new Step 2 output.
            (tmp_path / STEP2_DIR / '999_S_9999').mkdir(parents=True)
        subprocess.run([*step2_args, '--dicom', dicom], check=True)
        assert not (tmp_path / 'metadata/nifti.json').exists()
        prepared = output / '999_S_9999'
        assert sorted(p.name for p in prepared.glob('T1/*')) == [
            '999_S_9999_T1_2019-12-30_I100.json', '999_S_9999_T1_2019-12-30_I100.nii.gz']
        assert len(list(prepared.glob('EPI/*.nii.gz'))) == 2
        manifest = prepared.parent / 'conversion-audit.tsv'
        original_json = {p.stem.rsplit('_I', 1)[1]: p.read_bytes() for p in prepared.glob('*/*.json')}
        saved = manifest.read_bytes()
        manifest.write_bytes(saved.replace(b'converted', b'held', 1))
        failure = subprocess.run(args, text=True, capture_output=True)
        assert failure.returncode and 'Step 2 conversion evidence changed' in failure.stderr
        assert not dataset.exists()
        assert not (tmp_path / 'metadata/bids_path_mapping.json').exists()
        manifest.write_bytes(saved)
        subprocess.run(args, check=True)
        assert not (tmp_path / 'metadata/current.json').exists()
        assert not (tmp_path / '02-bids').exists()
        archive_pack = import_module('🔴06-archive-merge.code.internal._06_01_pack')
        assert archive_pack.study_inputs(tmp_path) == (output, dataset)
        shared = archive_pack.populate(tmp_path, archive_pack.discover(tmp_path), include_work=False)
        archived = shared.files['evidence/original/conversion-audit.tsv'][0]
        assert archived == manifest
    checked = metadata.verify_conversion(dataset, receipt)
    evidence = metadata._evidence_rows(checked)
    assert len(evidence) == 4 and {r['SOURCE_IMAGE_ID'] for r in evidence} == {'100', '200', '201'}
    if not direct_dicom:
        run = metadata.conversion_record(dataset)
        assert run['original'] == str(output)
        assert run['step2']['selection_sha256'] == sha(receipt)
        for row in evidence:
            iid = row['SOURCE_IMAGE_ID']
            source_json = output / (row['ORIGINAL_NIFTI'].removesuffix('.nii.gz') + '.json')
            sidecar = (dataset / row['BIDS_NIFTI']).with_suffix('').with_suffix('.json')
            assert source_json.read_bytes() == original_json[iid]
            assert row['ORIGINAL_JSON_SHA256'] == sha(source_json)
            assert row['CONVERTED_JSON_SHA256'] == sha(sidecar)
            expected = dict(json.loads(original_json[iid]), ADNISubjectID='999_S_9999', ImageID=iid,
                            StudyDate='2019-12-30' if iid == '100' else '2020-01-01')
            expected['SeriesInstanceUID'] = row['SERIES_UID']
            if iid != '100':
                expected.update(TaskName='rest', MatchedT1ImageID='100')
            else:
                expected['MatchedFMRIImageID'] = sidecar.parent.parent.name.split('EPII')[1].split('T1I')[0]
            assert json.loads(sidecar.read_text()) == expected
        assert not (dataset / 'sourcedata').exists()
        participant = dataset / 'sub-999S9999/sub-999S9999_mapping.json'
        saved = participant.read_bytes()
        data = json.loads(saved)
        assert len(data['Sessions']) == 2
        data['Sessions'][0]['FMRI']['ImageID'] = '201'
        participant.write_text(json.dumps(data))
        with pytest.raises(ValueError, match='Participant record changed'):
            metadata.verify_conversion(dataset, receipt)
        from support.pipeline._participant_metadata import selection_digest
        data.pop('record_sha256')
        data['record_sha256'] = selection_digest(data)
        participant.write_text(json.dumps(data))
        with pytest.raises(ValueError, match='SessionID disagrees'):
            metadata.verify_conversion(dataset, receipt)
        participant.write_bytes(saved)
        original_t1, = prepared.glob('T1/*I100.json')
        saved = original_t1.read_bytes()
        original_t1.write_bytes(saved + b' ')
        with pytest.raises(ValueError, match='Original JSON changed'):
            metadata.verify_conversion(dataset, receipt)
        original_t1.unlink()
        with pytest.raises(ValueError, match='Original JSON changed or is missing'):
            metadata.verify_conversion(dataset, receipt)
        original_t1.write_bytes(saved)
        assert metadata.verify_conversion(dataset, receipt) == [participant]
        assert not (dataset / 'participants.tsv').exists()
        assert not (dataset / 'task-rest_bold.json').exists()
        assert 'task_metadata_sha256' not in run
    t1_hashes = set()
    for iid in ('200', '201'):
        ses = 'ses-EPII' + iid + 'T1I100'
        prefix = f'sub-999S9999_{ses}'
        folder = dataset / 'sub-999S9999' / ses
        expected = {f'anat/{prefix}_T1w.nii.gz', f'func/{prefix}_task-rest_bold.nii.gz'}
        if not direct_dicom:
            assert not (folder / (prefix + '_scans.tsv')).exists()
        for path in expected:
            assert (folder / path).with_suffix('').with_suffix('.json').is_file()
        t1_hashes.add(sha(folder / f'anat/{prefix}_T1w.nii.gz'))
    assert len(t1_hashes) == 1


def test_numbered_selection_and_preparation_from_participant_records(tmp_path):
    from test_study_commands import cli, make_existing_original, study_inputs

    study = tmp_path / 'study'
    step1 = study / 'Step01_selection'
    tables = study_inputs(study)
    raw = step1 / '1.clinical-data'
    raw.parent.mkdir()
    tables.rename(raw)
    for path in (study / 'collections').iterdir():
        path.rename(raw / path.name)
    (study / 'collections').rmdir()
    (study / 'LONI_download').rmdir()
    selection = '🔴01-selection/code/01_00_select_scans.py'
    selected = step1 / '2.selected-data'
    ptid = '999_S_9999'
    cli(selection, study)
    assert list((selected / ptid).glob('*.json')) == [selected / ptid / f'{ptid}_selection.json']
    first = read_subject(selected / ptid, 'Step01', ptid)
    assert first['selection']['pairs'][0]['epi_image_id'] == 'I200'
    assert not (selected / 'selected_subject_list.csv').exists()
    shutil.rmtree(selected)
    cli(selection, study)
    assert read_subject(selected / ptid, 'Step01', ptid)['pairs'] == first['pairs']
    make_existing_original(tmp_path, study / STEP2_DIR)
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    dataset = study / STEP3_DIR
    participant = dataset / 'sub-999S9999'
    manifest, = participant.glob('*_mapping.json')
    record = json.loads(manifest.read_text())
    assert record['selection']['pairs'] == first['selection']['pairs']
    shutil.rmtree(step1)
    shutil.rmtree(study / STEP2_DIR)
    prepare = '🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py'
    step4a = study / 'Step04A_preparation'
    for _ in range(2):
        cli(prepare, study)
        ready = read_subject(step4a / ptid, 'Step04A', ptid)
        assert ready['plans'][0]['epi_image_id'] == '200'
        assert not (study / 'shared-metadata').exists()
        shutil.rmtree(step4a)
    manifest.write_text(manifest.read_text().replace('I200', 'I999'))
    result = cli(prepare, study, success=False)
    assert 'Participant record changed' in result.stderr


@pytest.mark.skipif(not shutil.which('dcm2niix'), reason='dcm2niix executable required')
def test_step2_converts_selected_dicoms_after_raw_inputs_change(tmp_path):
    from test_study_commands import cli, study_inputs

    study = tmp_path / 'study'
    step1 = study / 'Step01_selection'
    tables = study_inputs(study)
    raw = step1 / '1.clinical-data'
    raw.parent.mkdir()
    tables.rename(raw)
    for path in (study / 'collections').iterdir():
        path.rename(raw / path.name)
    (study / 'collections').rmdir()
    (study / 'LONI_download').rmdir()
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    selected = step1 / '2.selected-data'
    receipt = json.loads((selected / '07.run-manifest.json').read_text())
    assert set(('candidates', 'download', 'mapping')) <= set(receipt['outputs'])

    # These files were inputs to selection, not inputs to conversion.
    (raw / 'EPI.csv').write_text('changed after selection\n')
    (raw / 'T1.csv').unlink()
    (raw / 'MRIQC.csv').write_text('changed after selection\n')
    unrelated = next(Path(item['path']) for key, item in receipt['outputs'].items()
                     if key not in ('candidates', 'download', 'mapping'))
    unrelated.write_bytes(unrelated.read_bytes() + b'\n')
    dicom = step1 / '3.downloaded-dcm'
    for iid in ('100', '200'):
        source(dicom, iid)
    for key in ('candidates', 'download', 'mapping'):
        consumed = Path(receipt['outputs'][key]['path'])
        saved = consumed.read_bytes()
        consumed.write_bytes(saved + b'\n')
        failed_output = study / ('tampered-' + key)
        failure = cli('🔴02-dicom-to-nifti/code/02_00_convert_dicom.py', study,
                      failed_output, success=False)
        assert 'changed' in (failure.stdout + failure.stderr).lower()
        assert not list(failed_output.rglob('*.nii.gz'))
        consumed.write_bytes(saved)
    cli('🔴02-dicom-to-nifti/code/02_00_convert_dicom.py', study)

    output = study / STEP2_DIR
    records = {row['IMAGE_ID']: row for row in read(output / 'conversion-audit.tsv')}
    assert set(records) == {'100', '200'}
    for iid, modality, shape, count in [('100', 'T1', (16, 16, 4), 4),
                                         ('200', 'EPI', (16, 16, 4, 3), 12)]:
        image = output / records[iid]['original_nifti']
        values = np.asarray(nib.load(image).dataobj)
        assert values.shape == shape
        assert sorted(set(values.ravel())) == list(range(1, count + 1))
        assert records[iid]['NIFTI_SHA256'] == sha(image)

    raw.rename(tmp_path / 'archived-clinical-data')
    rerun = study / 'without-clinical-data'
    cli('🔴02-dicom-to-nifti/code/02_00_convert_dicom.py', study, rerun)
    assert {row['IMAGE_ID']: row['status'] for row in read(rerun / 'conversion-audit.tsv')} == {
        '100': 'converted', '200': 'converted'}


@pytest.mark.skipif(not shutil.which('dcm2niix'), reason='dcm2niix executable required')
@pytest.mark.parametrize('legacy', [False, True])
def test_rebuild_step3_from_step2_with_no_original_selection(tmp_path, legacy):
    from test_study_commands import cli, study_inputs

    study = tmp_path / 'study'
    tables = study_inputs(study)
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    ptid = '999_S_9999'
    selection = study / 'Step01_selection/2.selected-data' / ptid / f'{ptid}_selection.json'
    if legacy:
        selection.rename(selection.with_name('subject.json'))
    raw = study / 'LONI_download/sourcedata'
    for iid in ('100', '200'):
        source(raw, iid)
    cli('🔴02-dicom-to-nifti/code/02_00_convert_dicom.py', study)
    participant = study / STEP2_DIR / '999_S_9999'
    record = participant / f'{ptid}_conversion.json'
    if legacy:
        record = record.rename(participant / 'subject.json')
    converted = read_subject(participant, 'Step02', participant.name)
    assert converted['selection']['pairs'][0]['epi_image_id'] == 'I200'
    step2 = study / STEP2_DIR
    audits = {row['IMAGE_ID']: row for row in read(step2 / 'conversion-audit.tsv')}
    images = {iid: step2 / row['original_nifti'] for iid, row in audits.items()}

    # A valid Step 1 receipt cannot authorize a different Step 2 image.
    epi = images['200']
    saved_epi = epi.read_bytes()
    epi.write_bytes(images['100'].read_bytes())
    result = cli('🔴03-bids/code/02_00_prepare_bids.py', study, success=False)
    assert 'changed' in (result.stdout + result.stderr).lower()
    assert not (study / STEP3_DIR).exists()
    epi.write_bytes(saved_epi)

    # Step 1's receipt remains discoverable, but its original inputs and tables
    # are no longer inputs to Step 3 once Step 2 has recorded the selection.
    receipt_path = study / 'Step01_selection/2.selected-data/07.run-manifest.json'
    receipt = json.loads(receipt_path.read_text())
    (tables / 'MRIQC.csv').write_text('changed after conversion\n')
    (study / 'collections/EPI.csv').unlink()
    Path(receipt['outputs']['candidates']['path']).write_text('changed after conversion\n')
    Path(receipt['outputs']['mapping']['path']).unlink()
    assert receipt_path.is_file()
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    bids_root = study / STEP3_DIR
    session = bids_root / 'sub-999S9999/ses-EPII200T1I100'
    prefix = 'sub-999S9999_ses-EPII200T1I100'
    for iid, folder, suffix in [('100', 'anat', 'T1w'), ('200', 'func', 'task-rest_bold')]:
        image = session / folder / f'{prefix}_{suffix}.nii.gz'
        sidecar = image.with_suffix('').with_suffix('.json')
        original_json = images[iid].with_suffix('').with_suffix('.json')
        assert sha(image) == audits[iid]['NIFTI_SHA256'] == sha(images[iid])
        expected = dict(json.loads(original_json.read_text()), ADNISubjectID='999_S_9999',
                        ImageID=iid, StudyDate='2020-01-01', SeriesInstanceUID='1.2.' + iid)
        if iid == '200':
            expected.update(TaskName='rest', MatchedT1ImageID='100')
        else:
            expected['MatchedFMRIImageID'] = '200'
        assert json.loads(sidecar.read_text()) == expected
    shutil.rmtree(bids_root)
    shutil.rmtree(study / 'Step01_selection')
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    bids = study / STEP3_DIR / 'sub-999S9999'
    assert json.loads((bids / (bids.name + '_mapping.json')).read_text())['selection'] == converted['selection']
    shutil.rmtree(study / STEP3_DIR)
    (study / STEP2_DIR / 'conversion-audit.tsv').unlink()
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    assert json.loads((bids / (bids.name + '_mapping.json')).read_text())['selection'] == converted['selection']
    shutil.rmtree(study / STEP3_DIR)
    other = participant / (f'{ptid}_conversion.json' if legacy else 'subject.json')
    other.write_bytes(record.read_bytes())
    result = cli('🔴03-bids/code/02_00_prepare_bids.py', study, success=False)
    assert 'Conflicting participant records' in result.stderr
    other.unlink()
    record.write_text('{}')
    result = cli('🔴03-bids/code/02_00_prepare_bids.py', study, success=False)
    assert 'Participant record changed' in result.stderr


@pytest.mark.skipif(not shutil.which('dcm2niix'), reason='dcm2niix executable required')
def test_paired_dataset_never_publishes_half_a_session(tmp_path):
    receipt = mapped_selection(tmp_path)
    dicom, dataset = tmp_path / 'download', tmp_path / 'bids'
    source(dicom, '200')
    assert direct.convert(receipt, dicom, dataset) == (0, 3)
    assert not list(dataset.glob('sub-*')) and not (dataset / '.acquisitions').exists()
    audits = read(dataset / direct.EVIDENCE / 'conversion-audit.tsv')
    assert len(audits) == 4 and all(not r['bids_nifti'] for r in audits)
    assert any(r['IMAGE_ID'] == '200' and 'Paired acquisition' in r['reason'] for r in audits)


@pytest.mark.parametrize('use_uid', [True, False])
def test_philips_repair_is_pinned_to_mapped_epi_and_stage_one_nfq(tmp_path, use_uid):
    from test_bids_binding import fixture
    from test_image_selection import collection, selection
    from test_source_qc import quality, spine, step

    binding = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code.internal.bids_identity._02_26_bind_pairs')
    _, _, _, _, template = fixture(tmp_path)
    original = tmp_path / 'nifti_from_dicom'
    scans, grades, collection_rows = [], [], []
    for iid, mod, folder, day in [('100', 'T1', 'anat', '2019-12-30'),
                                  ('200', 'EPI', 'func', '2020-01-01'), ('201', 'EPI', 'func', '2020-01-01')]:
        root = original / '999_S_9999' / mod
        root.mkdir(parents=True, exist_ok=True)
        src, = template.glob(f'sub-*/ses-*/{folder}/*.nii.gz')
        name = root / f'999_S_9999_{mod}_{day}_I{iid}'
        shutil.copyfile(src, name.with_suffix('.nii.gz'))
        meta = json.loads(src.with_suffix('').with_suffix('.json').read_text())
        meta.update(Manufacturer='Philips', SeriesInstanceUID='1.2.' + iid, AcquisitionDateTime=day + 'T12:00:00')
        if mod == 'EPI':
            meta.pop('SliceTiming')
        if iid == '201':
            meta.pop('PhaseEncodingDirection')
        name.with_suffix('.json').write_text(json.dumps(meta))
        series = 'BOLD' if mod == 'EPI' else 'T1w'
        scans.append(dict(spine(iid, day), SeriesType=series, SeriesInstanceUID=meta['SeriesInstanceUID'],
                          SeriesDescription='Resting State fMRI' if mod == 'EPI' else 'MPRAGE'))
        grades.append(quality(iid, SERIES_DATE=day, SERIES_TYPE=series, SERIESINSTANCEUID=meta['SeriesInstanceUID']))
        collection_rows.append(collection(iid, day))

    mriqc, mayo, nfq = tmp_path / 'mriqc.csv', tmp_path / 'mayo.csv', tmp_path / 'nfq.csv'
    write(mriqc, scans)
    write(mayo, grades)
    timing_rows = []
    for iid in ('200', '201'):
        identity = (dict(SeriesInstanceUID='1.2.' + iid) if use_uid else
                    dict(SERIESNUMBER=iid, SERIESDATE='20200101', SERIESTIME='12:00:01'))
        timing_rows.append(dict(RID=9999, MANUFACTURER='Philips', SCANDATE='20200101', OVERALLQC=2,
                                REPETITIONTIME=2000, SLICETIMING='10_10.5_11_11.5', **identity))
    write(nfq, timing_rows)
    qc = tmp_path / 'source-qc'
    step.process({'MRIQC': mriqc, 'ADNI3_QC': mayo}, {'1': nfq}, qc)
    collection_path = tmp_path / 'collection.csv'
    write(collection_path, collection_rows)
    selected = tmp_path / '01-selection/images'
    config = tmp_path / 'selection.json'
    direct.save(config, dict(collections=[dict(path=str(collection_path), phase='ADNI3')],
                             source_qc=str(qc), output_dir=str(selected)))
    selection.run(config)
    receipt = selected / selection.NAMES['receipt']

    dataset = tmp_path / 'bids'
    step3 = Path(__file__).resolve().parents[2] / '🔴03-bids/code/02_00_prepare_bids.py'
    subprocess.run([sys.executable, step3, tmp_path], check=True)
    hashes = metadata.verify_conversion(dataset, receipt)
    assert not (dataset / 'sourcedata').exists()
    raw, = dataset.glob('sub-*/ses-EPII200T1I100/func/*.json')
    unsigned, = dataset.glob('sub-*/ses-EPII201T1I100/func/*.json')
    assert 'SliceTiming' not in json.loads(raw.read_text())
    assert 'PhaseEncodingDirection' not in json.loads(unsigned.read_text())
    baseline = {p: sha(p) for p in dataset.rglob('*') if p.is_file()}

    command = Path(__file__).resolve().parents[2] / '🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py'
    args = [sys.executable, command, tmp_path]
    if use_uid:
        args.extend(['--philips-nfq', nfq])
    subprocess.run(args, check=True)
    out = tmp_path / 'Step04A_preparation/binding'
    prepared = out / 'metadata'
    report = json.loads((prepared / 'preparation.json').read_text())
    evidence = report['philips_nfq']
    audit = evidence['repairs']['200']
    assert set(evidence['repairs']) == {'200', '201'} and evidence['sha256'] == sha(nfq)
    assert not evidence['unresolved']
    assert audit['match_basis'] == ('series-uid' if use_uid else 'rid-date-series-number-time')
    target = prepared / raw.relative_to(dataset)
    held = json.loads((prepared / unsigned.relative_to(dataset)).read_text())
    assert 'PhaseEncodingDirection' not in held and held['SliceTiming'] == [0, .5, 1, 1.5]
    staged = json.loads(raw.read_text())
    assert staged['TaskName'] == 'rest' and staged['ImageID'] == '200'
    assert staged['ADNISubjectID'] == '999_S_9999' and staged['StudyDate'] == '2020-01-01'
    sidecar = report['sidecars'][str(raw.relative_to(dataset))]
    assert sidecar == dict(original_json_sha256=baseline[raw], repaired_json_sha256=sha(target))
    assert audit['nfq_row'] == 2 and audit['original_json_sha256'] == baseline[raw]
    assert audit['repaired_json_sha256'] == sha(target)
    content = target.read_bytes()
    assert json.loads(content) == {**staged, 'SliceTiming': [0, .5, 1, 1.5]}
    assert {p for p in prepared.rglob('*') if p.is_file()} == {
        prepared / 'preparation.json', target, prepared / unsigned.relative_to(dataset)}
    assert {p: sha(p) for p in dataset.rglob('*') if p.is_file()} == baseline
    plan, = json.loads((out / binding.NAMES['plans']).read_text())
    verified = binding.verify_plan(out / binding.NAMES['receipt'], plan['epi_key'])
    assert verified['epi_image_id'] == '200' and verified['t1_image_id'] == '100'
    assert verified['t1']['JSON_SHA256'] == sha(verified['t1']['BIDS_JSON_PATH'])
    assert json.loads(Path(verified['t1']['BIDS_JSON_PATH']).read_text())['MatchedFMRIImageID'] == '200'
    assert Path(verified['epi']['BIDS_JSON_PATH']) == target
    assert Path(verified['epi']['BIDS_NIFTI_PATH']) == raw.with_suffix('.nii.gz')
    assert {row['EPI_IMAGE_ID']: row['PREPROCESSING_READY'] for row in read(out / binding.NAMES['epi'])} == {
        '200': 'True', '201': 'False'}

    # Exercise the actual Step 4B isolation and intake checks without starting containers.
    from test_bids_binding import prepare_bound, seeded
    config = prepare_bound(tmp_path, seeded, {'output_dir': out}, {'EPI_KEY': verified['epi_key']})
    assert seeded.dispatch(config, 'check')['verified_pair'] == verified['epi_key']
    inputs = json.loads((config.parent / 'isolated-inputs.json').read_text())['files']
    assert len(inputs) == 4 and {Path(i['source']) for i in inputs} >= {target, raw.with_suffix('.nii.gz')}
    assert all('EPII201' not in i['source'] for i in inputs)
    subprocess.run(args, check=True)
    assert metadata.verify_conversion(dataset, receipt) == hashes
    assert target.read_bytes() == content
    target.write_text(json.dumps({**json.loads(content), 'SliceTiming': [0, .1, .2, .3]}))
    assert metadata.verify_conversion(dataset, receipt) == hashes
    with pytest.raises(ValueError, match='fingerprint changed'):
        binding.verify_plan(out / binding.NAMES['receipt'], plan['epi_key'])
    target.write_bytes(content)
    nfq_bytes = nfq.read_bytes()
    nfq.write_text(nfq.read_text().replace('10.5', '10.7'))
    with pytest.raises(ValueError, match='fingerprint changed'):
        binding.verify_plan(out / binding.NAMES['receipt'], plan['epi_key'])
    nfq.write_bytes(nfq_bytes)
    assert binding.verify_plan(out / binding.NAMES['receipt'], plan['epi_key']) == verified
    subprocess.run(args[:3], check=True)
    original_epi, = original.glob('*/EPI/*I200.json')
    assert sha(original_epi) == next(r['ORIGINAL_JSON_SHA256'] for r in metadata._evidence_rows(hashes)
                                     if r['SOURCE_IMAGE_ID'] == '200')
    assert 'SliceTiming' not in json.loads(original_epi.read_text())
    assert {p: sha(p) for p in dataset.rglob('*') if p.is_file()} == baseline


def test_unreviewed_timing_change_fails_paired_conversion_verification(tmp_path):
    from test_bids_binding import fixture
    receipt = mapped_selection(tmp_path)
    _, _, _, _, dataset = fixture(tmp_path)
    sidecar, = dataset.glob('sub-*/ses-*/func/*.json')
    image = sidecar.with_suffix('.nii.gz')
    meta = {**json.loads(sidecar.read_text()), 'ImageID': '200'}
    sidecar.write_text(json.dumps(meta))
    record = dict(SOURCE_PTID='999_S_9999', STUDY_DATE='2020-01-01', MODALITY='EPI', SOURCE_IMAGE_ID='200',
                  SERIES_UID='1.2.200', BIDS_NIFTI=str(image.relative_to(dataset)), NIFTI_SHA256=sha(image),
                  CONVERTED_JSON_SHA256=sha(sidecar), DICOM_MANIFEST_SHA256='')
    where = dataset / direct.EVIDENCE
    where.mkdir(parents=True)
    direct.write_evidence(where, [record], [], direct.HASH_FIELDS, direct.AUDIT_FIELDS, receipt, sha(receipt),
                          source_layout='Original', session_scheme='image_ids')
    sidecar.write_text(json.dumps({**meta, 'SliceTiming': [0, .3, .8, 1.3]}))
    with pytest.raises(ValueError, match='changed at the recorded pair path'):
        metadata.verify_conversion(dataset, receipt)
