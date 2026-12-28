"""Arrange selected NIfTI/JSON pairs from a participant directory as BIDS."""
from importlib import import_module
import sys
from pathlib import Path
from collections import Counter, defaultdict
import gzip
import hashlib
import json
import math
import re
import shutil
from tempfile import TemporaryDirectory

import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import nibabel as nib
from pydicom.uid import RE_VALID_UID

scan_date = import_module('01-selection.code.image_selection.01_05_selection_identity').scan_date
from _shared import new_output, read, sha
_convert_dicom = import_module('03-bids.code.02_03_convert_dicom')
AUDIT_FIELDS = _convert_dicom.AUDIT_FIELDS
EVIDENCE = _convert_dicom.EVIDENCE
GENERATOR = _convert_dicom.GENERATOR
HASH_FIELDS = _convert_dicom.HASH_FIELDS
ORIGINAL_HASH_FIELDS = _convert_dicom.ORIGINAL_HASH_FIELDS
HeldSeries = _convert_dicom.HeldSeries
conversion_stems = _convert_dicom.conversion_stems
original_stem = _convert_dicom.original_stem
pair_mapping = _convert_dicom.pair_mapping
philips_repairs = _convert_dicom.philips_repairs
publish_pairs = _convert_dicom.publish_pairs
save = _convert_dicom.save
selected_rows = _convert_dicom.selected_rows
validate_image = _convert_dicom.validate_image
write_bids_metadata = _convert_dicom.write_bids_metadata
write_evidence = _convert_dicom.write_evidence
_restore_phase_encoding = import_module('03-bids.code.02_27_restore_phase_encoding')
phase_repairs = _restore_phase_encoding.phase_repairs
verify_mayo_source = _restore_phase_encoding.verify_mayo_source
binding = import_module('03-bids.code.bids_identity.02_26_bind_pairs')


def discover_rows(original):
    """Index complete and incomplete pairs by the acquisition identity in the file names."""
    pattern = re.compile(r'(\d{3}_S_\d{4,})_(EPI|T1)_(\d{4}-\d{2}-\d{2})_I(0|[1-9]\d*)')
    by_id = {}
    for path in original.glob('*/*/*'):
        if path.parent.name not in ('EPI', 'T1') or not path.name.endswith(('.json', '.nii.gz')):
            continue
        stem = path.name.removesuffix('.json').removesuffix('.nii.gz')
        match = pattern.fullmatch(stem)
        if not match or path.parent.parts[-2:] != match.groups()[:2]:
            raise ValueError(f'File name disagrees with the expected participant/modality layout: {path}')
        ptid, modality, day, iid = match.groups()
        row = dict(PTID=ptid, MODALITY=modality, MRI_STUDY_DATE=scan_date(day), IMAGE_ID=iid,
                   DOWNLOAD_TIER='', SERIES_UID=None)
        if by_id.setdefault(iid, row) != row:
            raise ValueError(f'Multiple NIfTI acquisitions for Image ID I{iid}')
    if not by_id:
        raise ValueError(f'No NIfTI/JSON acquisitions found in {original}')
    return sorted(by_id.values(), key=lambda r: (r['PTID'], r['MRI_STUDY_DATE'], r['MODALITY'], int(r['IMAGE_ID'])))


def managed_records(original, selection_hash):
    directory = original / EVIDENCE
    if not directory.exists() and not directory.is_symlink():
        return None
    manifest = directory / 'conversion.json'
    hashes = directory / 'conversion-hashes.csv'
    audit = directory / 'conversion-audit.tsv'
    if any(p.resolve() != p or not p.is_file() for p in (manifest, hashes, audit)):
        raise ValueError('Incomplete or redirected Original conversion evidence')
    run = binding.read_json(manifest)
    if (selection_hash != run['selection_sha256'] or sha(hashes) != run['evidence_sha256']
            or sha(audit) != run['audit_sha256']):
        raise ValueError('Original conversion evidence or Stage 1 selection changed')
    records = read(hashes, ORIGINAL_HASH_FIELDS)
    indexed = {r['SOURCE_IMAGE_ID']: r for r in records}
    if len(records) != len(indexed):
        raise ValueError('Duplicate Image ID in Original conversion evidence')
    return indexed


def validate_dicom_record(original, row, rec, relative, nifti_hash, json_hash):
    iid = row['IMAGE_ID']
    identity = ('ORIGINAL_NIFTI', 'SOURCE_PTID', 'STUDY_DATE', 'MODALITY', 'SERIES_UID')
    expected = (str(relative), row['PTID'], row['MRI_STUDY_DATE'], row['MODALITY'], row['SERIES_UID'])
    if (tuple(rec[key] for key in identity) != expected or rec['NIFTI_SHA256'] != nifti_hash
            or rec['CONVERTED_JSON_SHA256'] != json_hash):
        raise ValueError(f'Original file or acquisition identity changed for I{iid}')
    record_path = EVIDENCE / 'series' / f'I{iid}.json'
    record = original / record_path
    if record.resolve() != record or not record.is_file():
        raise ValueError(f'Missing or redirected DICOM evidence for I{iid}')
    record_data = record.read_bytes()
    dicom_hash = hashlib.sha256(record_data).hexdigest()
    if dicom_hash != rec['DICOM_MANIFEST_SHA256']:
        raise ValueError(f'Original DICOM evidence changed for I{iid}')
    source = json.loads(record_data)
    if source['image_id'] != iid or source['series_uid'] != row['SERIES_UID'] or not source['instances']:
        raise ValueError(f'Original DICOM identity differs for I{iid}')
    return record_path, record_data


def verify_payload(image_path):
    """Check the gzip CRC and the entire voxel extent without loading the scan into memory."""
    image = nib.load(image_path)
    expected_bytes = image.dataobj.offset + math.prod(image.shape) * image.get_data_dtype().itemsize
    with gzip.open(image_path, 'rb') as stream:
        size = 0
        while chunk := stream.read(1024 * 1024):
            size += len(chunk)
    if size < expected_bytes:
        raise HeldSeries('Original NIfTI payload is shorter than its header declares')


def bids_sidecar(staged, meta, row, external):
    try:
        if not isinstance(meta, dict):
            raise HeldSeries('Expected a JSON object')
        if meta.get('Modality', 'MR') != 'MR':
            raise HeldSeries('Non-MR sidecar in the NIfTI input directory')
        patient = re.fullmatch(r'(?:ADNI[_-]?)?(\d{3})_?S_?(\d{4,})', str(meta.get('PatientID', '')), re.I)
        if patient and '_S_'.join(patient.groups()) != row['PTID']:
            raise HeldSeries('Original sidecar participant differs from the Original file name')
        if row['MODALITY'] == 'EPI' and meta.get('TaskName'):
            task = re.sub(r'[-_\s]+', '', str(meta['TaskName']).casefold())
            if not re.fullmatch(r'(rest(ing)?(state)?(fmri|bold)?|rsfmri)((with)?eyes(open|closed))?', task):
                raise HeldSeries('Original sidecar TaskName conflicts with resting BOLD')
        uid = meta.get('SeriesInstanceUID')
        if uid is not None:
            if not isinstance(uid, str) or len(uid) > 64 or not re.fullmatch(r'[0-9]+(?:\.[0-9]+)+', uid):
                raise HeldSeries('Invalid Original sidecar series UID')
            # Some archived ADNI UIDs contain padded components. Keep them verbatim
            # only when they match the series already verified by Step 1.
            if uid != row['SERIES_UID'] and not RE_VALID_UID.fullmatch(uid):
                raise HeldSeries('Invalid Original sidecar series UID')
        expected = row if row['SERIES_UID'] is not None else {**row, 'SERIES_UID': uid}
        normalized = validate_image(staged, dict(meta), expected)
        for field in ('PatientName', 'PatientID', 'PatientBirthDate', 'PatientBirthTime',
                      'PatientAddress', 'PatientTelephoneNumbers', 'OtherPatientIDs', 'OtherPatientNames'):
            normalized.pop(field, None)
        if not uid and external:
            # A file name alone cannot corroborate the UID used by downstream binding.
            normalized.pop('SeriesInstanceUID', None)
        if external:
            verify_payload(staged)
        return normalized
    except (ValueError, TypeError, EOFError, OSError, zlib.error) as exc:
        raise HeldSeries(str(exc)) from exc


def import_pair(original, dataset, row, bids_stem, managed, work):
    iid = row['IMAGE_ID']
    stem = original_stem(row)
    relative = stem.with_suffix('.nii.gz')
    image, sidecar = original / relative, original / stem.with_suffix('.json')
    rec = None if managed is None else managed.get(iid)
    if any(p.resolve() != p for p in (image, sidecar)):
        raise ValueError(f'Redirected Original path for I{iid}')
    if not image.is_file() or not sidecar.is_file():
        if rec is not None:
            raise ValueError(f'Recorded Original pair missing for I{iid}')
        raise HeldSeries(f'Missing Original NIfTI/JSON pair at {stem}')
    if managed is not None and rec is None:
        raise ValueError(f'Original pair has no matching conversion evidence for I{iid}')

    staged = work / 'image.nii.gz'
    shutil.copyfile(image, staged)
    nifti_hash = sha(staged)
    data = sidecar.read_bytes()
    json_hash = hashlib.sha256(data).hexdigest()
    if sha(image) != nifti_hash:
        raise ValueError(f'Original image changed during import for I{iid}')
    dicom_record = None
    if rec is not None:
        dicom_record = validate_dicom_record(original, row, rec, relative, nifti_hash, json_hash)

    try:
        meta = json.loads(data)
    except ValueError as exc:
        raise HeldSeries('Invalid Original sidecar JSON') from exc
    normalized = bids_sidecar(staged, meta, row, external=rec is None)
    output = dataset / bids_stem.with_suffix('.nii.gz')
    output.parent.mkdir(parents=True, exist_ok=True)
    staged.rename(output)
    output_json = dataset / bids_stem.with_suffix('.json')
    if normalized == meta:
        output_json.write_bytes(data)
    else:
        save(output_json, normalized)
    if dicom_record is not None:
        path, content = dicom_record
        (dataset / path).write_bytes(content)
    return dict(SOURCE_PTID=row['PTID'], STUDY_DATE=row['MRI_STUDY_DATE'], MODALITY=row['MODALITY'],
                SOURCE_IMAGE_ID=iid, SERIES_UID=normalized.get('SeriesInstanceUID', ''),
                NIFTI_SHA256=nifti_hash, BIDS_NIFTI=str(output.relative_to(dataset)),
                CONVERTED_JSON_SHA256=sha(output_json), DICOM_MANIFEST_SHA256=rec['DICOM_MANIFEST_SHA256'] if rec else '',
                ORIGINAL_NIFTI=str(relative), ORIGINAL_JSON_SHA256=json_hash)


def convert_original_to_bids(receipt, original, destination, *, philips_nfq=None, mayo_qc=None):
    if not original.is_dir():
        raise ValueError(f'Missing NIfTI directory: {original}')
    new_output(destination, [original, receipt.parent] if receipt else [original])
    selection_hash = sha(receipt) if receipt else None
    proof = binding.proof_files(receipt) if receipt else None
    rows = selected_rows(proof) if proof else discover_rows(original)
    mapping = pair_mapping(proof, rows) if proof else None
    if philips_nfq and mapping is None:
        raise ValueError('--philips-nfq requires a Stage 1 Image ID mapping.')
    if mayo_qc:
        verify_mayo_source(mayo_qc, proof, mapping)
    managed = managed_records(original, selection_hash)
    uid_counts = Counter(r['SERIES_UID'] for r in rows)
    destination.parent.mkdir(parents=True, exist_ok=True)
    records, audits = [], []
    scans = defaultdict(list)
    with TemporaryDirectory(dir=destination.parent, prefix='.adni-bids-') as tmp:
        dataset = Path(tmp) / 'rawdata'
        directory = dataset / EVIDENCE
        (directory / 'series').mkdir(parents=True)
        for row, (sub, ses, stem) in zip(rows, conversion_stems(rows, mapping), strict=True):
            report = {key: row[key] for key in AUDIT_FIELDS[:5]}
            audits.append(report)
            try:
                if receipt and (not row['SERIES_UID'] or uid_counts[row['SERIES_UID']] != 1):
                    raise HeldSeries('Stage 1 series UID missing or ambiguous')
                with TemporaryDirectory(dir=tmp) as work:
                    record = import_pair(original, dataset, row, stem, managed, Path(work))
            except HeldSeries as exc:
                report.update(status='held', reason=str(exc), bids_nifti='')
                continue
            records.append(record)
            report.update(status='converted', reason='', bids_nifti=record['BIDS_NIFTI'])
            if mapping is None:
                scans[sub, ses].append({'filename': str(Path(record['BIDS_NIFTI']).relative_to(Path(sub, ses)))})
        audit_fields = list(AUDIT_FIELDS)
        if mapping is not None:
            records, audits, scans = publish_pairs(dataset, mapping, records, audits)
            audit_fields.append('bids_session_id')
        write_bids_metadata(dataset, scans, [{'Name': GENERATOR}], paired=mapping is not None)
        phase = phase_repairs(dataset, directory, proof, records) if mayo_qc else None
        repairs = philips_repairs(dataset, proof, records, philips_nfq) if philips_nfq else None
        write_evidence(directory, records, audits, [*HASH_FIELDS, 'ORIGINAL_NIFTI', 'ORIGINAL_JSON_SHA256'],
                       audit_fields, receipt, selection_hash, source_layout='Original', original=str(original),
                       phase_encoding=phase, philips_nfq=repairs, session_scheme='image_ids' if mapping is not None else None)
        if receipt:
            binding.proof_files(receipt)
        if (receipt and sha(receipt) != selection_hash) or destination.exists():
            raise ValueError('Selection changed or BIDS destination already exists')
        dataset.rename(destination)
    return len({r['SOURCE_IMAGE_ID'] for r in records}), len(rows)
