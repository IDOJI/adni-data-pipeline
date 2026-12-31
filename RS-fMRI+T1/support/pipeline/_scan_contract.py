"""Data formats shared by selection records, acquisition files and BIDS evidence."""
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
import gzip
import hashlib
import json
import zlib
import math
import re
import shutil

from support.pipeline._shared import new_output, read, read_json, resident_sha, sha, true, write

VERSION = 'image_pair_selection_v4'
MAPPING_FIELDS = ('subject_id', 'bids_subject_id', 'bids_session_id', 'epi_image_id', 't1_image_id',
                  'epi_date', 't1_date', 'interval_days', 'epi_visit', 't1_visit')
SELECTION_VERSION = VERSION
STEP2_AUDIT = 'conversion-audit.tsv'
EVIDENCE = Path('sourcedata/conversion')
GENERATOR = 'ADNI Image ID conversion'
TIERS = {'source_qc_pass', 'for_qc_review'}
PARTICIPANT = re.compile(r'\d{3}_S_\d{4,}')
HASH_FIELDS = ['SOURCE_PTID', 'STUDY_DATE', 'MODALITY', 'SOURCE_IMAGE_ID', 'SERIES_UID',
               'NIFTI_SHA256', 'BIDS_NIFTI', 'CONVERTED_JSON_SHA256', 'DICOM_MANIFEST_SHA256']
ORIGINAL_HASH_FIELDS = ['ORIGINAL_NIFTI' if field == 'BIDS_NIFTI' else field for field in HASH_FIELDS]
AUDIT_FIELDS = ['IMAGE_ID', 'PTID', 'MRI_STUDY_DATE', 'MODALITY', 'DOWNLOAD_TIER', 'status', 'reason', 'bids_nifti']


class HeldSeries(ValueError):
    """An individual acquisition needs review before it can be published."""


def check_failure_folder(target, inputs):
    """Accept the stage's own history and run logs when its output is rebuilt."""
    if target.is_symlink() or (target.exists() and not target.is_dir()):
        raise ValueError(f'Redirected failure report folder: {target}')
    if not target.exists():
        new_output(target, inputs)
        return
    for item in inputs:
        root = Path(item).resolve()
        if target.is_relative_to(root) or root.is_relative_to(target):
            raise ValueError('Output and input paths must be disjoint')
    report = target / 'failed_scans.xlsx'
    if report.is_symlink() or (report.exists() and not report.is_file()):
        raise ValueError(f'Invalid failure report: {report}')


def _report_rows(path):
    from openpyxl import load_workbook
    workbook = load_workbook(path, read_only=True)
    try:
        return list(workbook.active.values)
    finally:
        workbook.close()


@contextmanager
def publish_failure_report(staged, target):
    """Keep previous reports and roll back only the current report on interruption."""
    if not target.exists():
        try:
            staged.rename(target)
            yield
        except BaseException:
            if not staged.exists():
                target.rename(staged)
            raise
        return
    report = target / 'failed_scans.xlsx'
    new = staged / report.name
    backup = None
    if report.exists():
        if _report_rows(report) == _report_rows(new):
            yield
            return
        backup = target / f'failed_scans-{sha(report)}.xlsx'
        if backup.is_symlink() or (backup.exists() and sha(backup) != sha(report)):
            raise ValueError(f'Conflicting prior failure report: {backup}')
        if not backup.exists():
            shutil.copyfile(report, backup)
    try:
        new.replace(report)
        yield
    except BaseException:
        if not new.exists():
            report.rename(new)
            if backup:
                shutil.copyfile(backup, report)
        raise


def save(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def participant(value):
    match = re.fullmatch(r'(?:sub-)?(?:ADNI)?(\d{3})_?S_?(\d{4,})', str(value or ''), re.IGNORECASE)
    if not match:
        raise ValueError('Missing or invalid participant identifier')
    return match[1] + '_S_' + match[2]


def image_id(value):
    token = str(value).strip()
    if not re.fullmatch(r'[Ii]?[0-9]+', token):
        raise ValueError('Image ID must be a numeric LONI image identifier')
    token = token.removeprefix('I').removeprefix('i')
    return str(int(token))


def pair_session_id(epi_image_id, t1_image_id):
    return f'ses-EPII{image_id(epi_image_id)}T1I{image_id(t1_image_id)}'


def scan_date(value):
    token = str(value).strip()
    for fmt in ('%Y-%m-%d', '%Y%m%d', '%m/%d/%Y', '%m/%d/%Y %H:%M:%S'):
        try:
            return datetime.strptime(token, fmt).date().isoformat()
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(token).date().isoformat()
    except ValueError as exc:
        raise ValueError('Missing or invalid actual acquisition date; VISCODE is not a date substitute') from exc


def original_stem(row):
    ptid, modality = row['PTID'], row['MODALITY']
    filename = f"{ptid}_{modality}_{row['MRI_STUDY_DATE']}_I{row['IMAGE_ID']}"
    return Path(ptid, modality, filename)


def pair_stem(pair, modality):
    sub, ses = pair['bids_subject_id'], pair['bids_session_id']
    folder, suffix = ('func', 'task-rest_bold') if modality == 'EPI' else ('anat', 'T1w')
    return Path(sub, ses, folder, f'{sub}_{ses}_{suffix}')


def verify_selection_tables(proof):
    """Check only the published tables consumed by conversion. Step 1 owns raw CSV validation."""
    outputs = proof['outputs']
    for name in ('candidates', 'download', 'mapping'):
        if name == 'mapping' and name not in outputs:
            continue  # Older selections list individual scans only.
        item = outputs[name]
        if resident_sha(item['path']) != item['sha256']:
            raise ValueError(f"Selection file changed: {item['path']}")


def selected_rows(proof):
    registry = read(proof['outputs']['candidates']['path'])
    if proof.get('kind') == SELECTION_VERSION:
        rows = [r for r in registry if true(r['PAIR_SELECTED'])]
        if any(r['DOWNLOAD_TIER'] != 'source_qc_pass' for r in rows):
            raise ValueError('Selected pair contains a source-QC hold.')
    else:
        rows = [r for r in registry if r['DOWNLOAD_TIER'] in TIERS]
    ids = [r['IMAGE_ID'] for r in rows]
    download = Path(proof['outputs']['download']['path']).read_text().splitlines()
    if not ids and proof.get('kind') == SELECTION_VERSION:
        raise ValueError('Stage 1 selected no complete pairs. Check its pairing review before conversion.')
    if not ids or len(set(ids)) != len(ids) or sorted('I' + i for i in ids) != sorted(download):
        raise ValueError('Download list and selected Image IDs are empty, duplicated or inconsistent.')
    for r in rows:
        if (not PARTICIPANT.fullmatch(r['PTID']) or r['MODALITY'] not in ('T1', 'EPI')
                or r['IMAGE_ID'] != image_id(r['IMAGE_ID']) or r['MRI_STUDY_DATE'] != scan_date(r['MRI_STUDY_DATE'])):
            raise ValueError('Invalid identifier in the Stage 1 selection.')
    return sorted(rows, key=lambda r: (r['PTID'], r['MRI_STUDY_DATE'], r['MODALITY'], int(r['IMAGE_ID'])))


def pair_mapping(proof, rows):
    """Validate the receipt-bound Stage 1 mapping against the actual acquisitions."""
    if proof.get('kind') != SELECTION_VERSION:
        return None
    mapping = read(proof['outputs']['mapping']['path'], MAPPING_FIELDS)
    return validate_pairs(mapping, rows)


def validate_pairs(mapping, rows):
    """Check pair identities and coverage for both tables and participant snapshots."""
    sources = {r['IMAGE_ID']: r for r in rows}
    if len(sources) != len(rows):
        raise ValueError('Duplicate selected Image ID.')
    used, epis = set(), set()
    for pair in mapping:
        ptid = pair['subject_id']
        epi, t1 = pair['epi_image_id'], pair['t1_image_id']
        if (not PARTICIPANT.fullmatch(ptid) or pair['bids_subject_id'] != 'sub-' + ptid.replace('_', '')
                or pair['bids_session_id'] != pair_session_id(epi, t1) or epi in epis):
            raise ValueError('Invalid or duplicated subject/session in the Stage 1 mapping.')
        epis.add(epi)
        for modality, token in [('EPI', epi), ('T1', t1)]:
            iid = image_id(token)
            source = sources.get(iid)
            if (token != 'I' + iid or not source or source['PTID'] != ptid or source['MODALITY'] != modality
                    or source['MRI_STUDY_DATE'] != pair[modality.lower() + '_date']):
                raise ValueError('Mapping and selected acquisition identity disagree.')
            used.add(iid)
        gap = (date.fromisoformat(pair['t1_date']) - date.fromisoformat(pair['epi_date'])).days
        if str(gap) != pair['interval_days']:
            raise ValueError('Mapping interval differs from the two acquisition dates.')
    if used != set(sources):
        raise ValueError('Selected Image IDs differ from the mapped pairs.')
    return mapping


STEP2_FIELDS = [*AUDIT_FIELDS[:-1], 'original_nifti', 'dicom_source_dirs', 'SERIES_UID',
                'NIFTI_SHA256', 'CONVERTED_JSON_SHA256', 'DICOM_MANIFEST_SHA256',
                'dcm2niix_version', 'options', 'selection', 'selection_sha256']


def audit_digest(rows):
    """Cover all rows, including held IDs, without a separate checksum file."""
    values = [[row.get(key, '') for key in STEP2_FIELDS] for row in rows]
    return hashlib.sha256(json.dumps(values, separators=(',', ':')).encode()).hexdigest()


def write_step2_audit(root, rows):
    digest = audit_digest(rows)
    write(root / STEP2_AUDIT, (dict(row, audit_sha256=digest) for row in rows),
          [*STEP2_FIELDS, 'audit_sha256'])


def read_step2_audit(root):
    path = root / STEP2_AUDIT
    if path.resolve() != path or not path.is_file():
        raise ValueError('Missing or redirected Step 2 conversion audit.')
    rows = read(path, [*STEP2_FIELDS, 'audit_sha256'])
    digest = audit_digest(rows)
    if not rows or any(row['audit_sha256'] != digest for row in rows):
        raise ValueError('Step 2 conversion evidence changed. Audit differs from the recorded checksum.')
    return rows


def step2_file_hashes(ptid, rows):
    """Index the original images and sidecars relative to one participant."""
    files = {}
    for row in rows:
        if row['status'] == 'converted':
            image = Path(row['original_nifti']).relative_to(ptid)
            files[str(image)] = row['NIFTI_SHA256']
            files[str(image.with_suffix('').with_suffix('.json'))] = row['CONVERTED_JSON_SHA256']
    return files


def participant_audits(root):
    """A copied participant folder includes its own scan inventory and conversion evidence."""
    from support.pipeline._participant_metadata import SUBJECT, read_subject
    folders = sorted(p for p in root.glob('*') if PARTICIPANT.fullmatch(p.name))
    if not any((p / SUBJECT).exists() or (p / SUBJECT).is_symlink() for p in folders):
        return []
    rows = []
    for folder in folders:
        record = read_subject(folder, 'Step02', folder.name)
        for row in record['scans']:
            if row['PTID'] != folder.name or row['selection_sha256'] != record['selection_sha256']:
                raise ValueError(f'Step 2 scan belongs to another participant: {folder.name}')
            rows.append(row)
    return rows


def step2_records(root, *, allow_partial=False):
    """Return verified acquisition records, or defer to the older layout or standalone files."""
    path = root / STEP2_AUDIT
    if path.exists() or path.is_symlink():
        rows = read_step2_audit(root)
    else:
        rows = participant_audits(root)
    if not rows:
        return None, None
    if (root / EVIDENCE).exists() or (root / EVIDENCE).is_symlink():
        raise ValueError('Conflicting Step 2 conversion records.')
    selections = {(r['selection'], r['selection_sha256']) for r in rows}
    if len(selections) != 1:
        raise ValueError('Conflicting Step 2 selection receipts.')
    receipt, digest = selections.pop()
    failures = failed_scans(rows)
    if failures and not allow_partial:
        raise ValueError('Step 2 has held or missing scans. Review the conversion audit.')
    records = {}
    for row in rows:
        if row['status'] != 'converted':
            continue
        iid = row['IMAGE_ID']
        if not re.fullmatch('[0-9a-f]{64}', row['DICOM_MANIFEST_SHA256']):
            raise ValueError('Invalid DICOM digest in Step 2 audit.')
        records[iid] = dict(SOURCE_IMAGE_ID=iid, SOURCE_PTID=row['PTID'], MODALITY=row['MODALITY'],
                            STUDY_DATE=row['MRI_STUDY_DATE'], SERIES_UID=row['SERIES_UID'],
                            ORIGINAL_NIFTI=row['original_nifti'], NIFTI_SHA256=row['NIFTI_SHA256'],
                            CONVERTED_JSON_SHA256=row['CONVERTED_JSON_SHA256'],
                            DICOM_MANIFEST_SHA256=row['DICOM_MANIFEST_SHA256'])
    return records, dict(selection=receipt, selection_sha256=digest, failures=failures, audit_only=True,
                         audit_rows=rows)


def failed_scans(rows):
    """Only an explicit conversion failure can exclude a participant."""
    failures = []
    seen = set()
    for row in rows:
        iid = row['IMAGE_ID']
        if iid in seen or image_id(iid) != iid:
            raise ValueError('Duplicate or invalid Image ID in Step 2 audit.')
        seen.add(iid)
        if row['status'] == 'converted':
            continue
        if row['status'] not in ('held', 'missing_dicom'):
            raise ValueError('Unknown conversion status in Step 2 audit.')
        if not PARTICIPANT.fullmatch(row.get('PTID', '')):
            raise ValueError('Missing participant for held or missing scans in Step 2 audit.')
        if row.get('MODALITY') not in ('EPI', 'T1'):
            raise ValueError('Missing or invalid modality for a failed Step 2 scan.')
        failures.append(row)
    return failures


def conversion_inventory(root):
    """Read converted acquisitions and failed scans from either Step 2 layout."""
    records, run = step2_records(root, allow_partial=True)
    if records is not None:
        return records, run
    directory = root / EVIDENCE
    if not directory.exists() and not directory.is_symlink():
        return None, None
    manifest = directory / 'conversion.json'
    hashes = directory / 'conversion-hashes.csv'
    audit = directory / 'conversion-audit.tsv'
    if any(p.resolve() != p or not p.is_file() for p in (manifest, hashes, audit)):
        raise ValueError('Incomplete or redirected Original conversion evidence')
    run = read_json(manifest)
    if (not isinstance(run, dict) or sha(hashes) != run.get('evidence_sha256')
            or sha(audit) != run.get('audit_sha256')):
        raise ValueError('Step 2 conversion evidence changed')
    records = read(hashes, ORIGINAL_HASH_FIELDS)
    indexed = {r['SOURCE_IMAGE_ID']: r for r in records}
    if len(records) != len(indexed):
        raise ValueError('Duplicate Image ID in Original conversion evidence')
    audits = read(audit, ('IMAGE_ID', 'status'))
    failures = failed_scans(audits)
    converted = {r['IMAGE_ID']: r for r in audits if r['status'] == 'converted'}
    if converted.keys() != indexed.keys() or any(
            row.get('PTID') and row['PTID'] != indexed[iid]['SOURCE_PTID'] for iid, row in converted.items()):
        raise ValueError('Step 2 conversion audit and image records disagree')
    return indexed, dict(run, audit_only=False, failures=failures)


def incomplete_participants(records, failures, selected=None):
    """Check the full selection before removing any participant from the pairs."""
    if selected is not None and failures:
        actual = {iid: (r['SOURCE_PTID'], r['MODALITY'], r['STUDY_DATE']) for iid, r in records.items()}
        actual.update({r['IMAGE_ID']: (r['PTID'], r['MODALITY'], r['MRI_STUDY_DATE']) for r in failures})
        expected = {r['IMAGE_ID']: (r['PTID'], r['MODALITY'], r['MRI_STUDY_DATE']) for r in selected}
        if actual != expected:
            raise ValueError('Step 2 audit and verified selection disagree.')
    return {r['PTID'] for r in failures}


def write_evidence(out, rows_evidence, audits, hash_fields, audit_fields, receipt, selection_hash, **provenance):
    write(out / 'conversion-hashes.csv', rows_evidence, hash_fields)
    write(out / 'conversion-audit.tsv', audits, audit_fields)
    save(out / 'conversion.json', dict(selection=str(receipt) if receipt else None, selection_sha256=selection_hash,
         evidence_sha256=sha(out / 'conversion-hashes.csv'), audit_sha256=sha(out / 'conversion-audit.tsv'),
         **provenance))


def validate_image(nii, meta, row):
    """Check the converted image and acquisition metadata against the selected series."""
    import nibabel as nib

    try:
        shape = nib.load(nii).shape
        if not isinstance(meta, dict) or len(shape) != (3 if row['MODALITY'] == 'T1' else 4) or min(shape) < 1:
            raise HeldSeries('Converted dimensions or sidecar disagree with the selected modality')
        image_type = meta.get('ImageType', [])
        if isinstance(image_type, str):
            image_type = image_type.split('\\')
        if (set(image_type) & {'P', 'PHASE', 'REAL', 'IMAGINARY'}
                or meta.get('ComplexImageComponent') in {'PHASE', 'REAL', 'IMAGINARY'}):
            raise HeldSeries('Phase, real or imaginary component cannot be published as a magnitude image')
        if meta.get('SeriesInstanceUID', row['SERIES_UID']) != row['SERIES_UID']:
            raise HeldSeries('Converter sidecar series UID differs from DICOM')
        if any(image_id(meta[k]) != row['IMAGE_ID'] for k in ('ImageID', 'ImageUID', 'LONIImage') if k in meta):
            raise HeldSeries('Converter sidecar Image ID differs from the source folder')
        if any(scan_date(str(meta[k]).split('T')[0]) != row['MRI_STUDY_DATE']
               for k in ('StudyDate', 'AcquisitionDate', 'AcquisitionDateTime') if meta.get(k)):
            raise HeldSeries('Converter sidecar date differs from Stage 1')
        if row['MODALITY'] == 'EPI':
            tr = float(meta.get('RepetitionTime', 0))
            if shape[3] < 2 or not math.isfinite(tr) or tr <= 0:
                raise HeldSeries('Resting BOLD needs multiple volumes and a positive repetition time')
        return meta
    except (nib.filebasedimages.ImageFileError, ValueError, TypeError) as exc:
        raise HeldSeries(str(exc)) from exc


def bids_metadata(raw, row):
    """Expected sidecar values at the Image ID path. Never modify the supplied dictionary."""
    ptid, iid, day = row['PTID'], row['IMAGE_ID'], row['MRI_STUDY_DATE']
    if not isinstance(raw, dict):
        raise ValueError(f'Expected a JSON object for I{iid}')
    if raw.get('ADNISubjectID') and participant(raw['ADNISubjectID']) != ptid:
        raise ValueError(f'Conflicting ADNISubjectID for I{iid}')
    if any(raw.get(key) not in (None, '') and image_id(raw[key]) != iid
           for key in ('ImageID', 'ImageUID', 'LONIImage')):
        raise ValueError(f'Conflicting Image ID for I{iid}')
    if raw.get('StudyDate') and scan_date(raw['StudyDate']) != day:
        raise ValueError(f'Conflicting StudyDate for I{iid}')
    result = dict(raw, ADNISubjectID=ptid, ImageID=iid, StudyDate=day)
    if row['MODALITY'] == 'EPI':
        if raw.get('TaskName') and not resting_task(raw['TaskName']):
            raise ValueError(f'Conflicting BOLD TaskName for I{iid}')
        result['TaskName'] = 'rest'
    return result


def resting_task(value):
    task = re.sub(r'[-_\s]+', '', str(value).casefold())
    return bool(re.fullmatch(r'(rest(ing)?(state)?(fmri|bold)?|rsfmri)((with)?eyes(open|closed))?', task))


def verify_payload(image_path):
    """Check the gzip CRC and the entire voxel extent without loading the scan into memory."""
    import nibabel as nib

    image = nib.load(image_path)
    expected_bytes = image.dataobj.offset + math.prod(image.shape) * image.get_data_dtype().itemsize
    with gzip.open(image_path, 'rb') as stream:
        size = 0
        while chunk := stream.read(1024 * 1024):
            size += len(chunk)
    if size < expected_bytes:
        raise HeldSeries('Original NIfTI payload is shorter than its header declares')


def bids_sidecar(staged, meta, row, external):
    from pydicom.uid import RE_VALID_UID

    try:
        if not isinstance(meta, dict):
            raise HeldSeries('Expected a JSON object')
        if meta.get('Modality', 'MR') != 'MR':
            raise HeldSeries('Non-MR sidecar in the NIfTI input directory')
        patient = re.fullmatch(r'(?:ADNI[_-]?)?(\d{3})_?S_?(\d{4,})', str(meta.get('PatientID', '')), re.I)
        if patient and '_S_'.join(patient.groups()) != row['PTID']:
            raise HeldSeries('Original sidecar participant differs from the Original file name')
        if row['MODALITY'] == 'EPI' and meta.get('TaskName') and not resting_task(meta['TaskName']):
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
