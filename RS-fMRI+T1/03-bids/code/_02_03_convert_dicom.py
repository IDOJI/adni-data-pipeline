"""Convert selected ADNI DICOM series to participant NIfTI folders or a BIDS dataset."""
from importlib import import_module
from pathlib import Path
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

import nibabel as nib
import pydicom

from support.pipeline._shared import new_output, read, sha, write
_selection_identity = import_module('01-selection.code.image_selection._01_05_selection_identity')
SELECTION_VERSION = _selection_identity.VERSION
MAPPING_FIELDS = _selection_identity.MAPPING_FIELDS
image_id = _selection_identity.image_id
pair_session_id = _selection_identity.pair_session_id
scan_date = _selection_identity.scan_date
_restore_phase_encoding = import_module('03-bids.code._02_27_restore_phase_encoding')
phase_repairs = _restore_phase_encoding.phase_repairs
verify_mayo_source = _restore_phase_encoding.verify_mayo_source
binding = import_module('03-bids.code.bids_identity._02_26_bind_pairs')


EVIDENCE = Path('sourcedata/conversion')
GENERATOR = 'ADNI Image ID conversion'
TIERS = {'source_qc_pass', 'for_qc_review'}
PARTICIPANT = re.compile(r'\d{3}_S_\d{4,}')
HASH_FIELDS = ['SOURCE_PTID', 'STUDY_DATE', 'MODALITY', 'SOURCE_IMAGE_ID', 'SERIES_UID',
               'NIFTI_SHA256', 'BIDS_NIFTI', 'CONVERTED_JSON_SHA256', 'DICOM_MANIFEST_SHA256']
ORIGINAL_HASH_FIELDS = ['ORIGINAL_NIFTI' if field == 'BIDS_NIFTI' else field for field in HASH_FIELDS]
AUDIT_FIELDS = ['IMAGE_ID', 'PTID', 'MRI_STUDY_DATE', 'MODALITY', 'DOWNLOAD_TIER', 'status', 'reason', 'bids_nifti']
HEADER_TAGS = ['SeriesInstanceUID', 'SOPInstanceUID', 'Modality', 'PatientID', 'StudyDate',
               'AcquisitionDate', 'AcquisitionDateTime']


class HeldSeries(ValueError):
    """An individual acquisition needs review before it can be published."""


def save(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def selected_rows(proof):
    registry = read(proof['outputs']['candidates']['path'])
    if proof.get('kind') == SELECTION_VERSION:
        rows = [r for r in registry if binding.true(r['PAIR_SELECTED'])]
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


def source_index(root, ids):
    if not root.is_dir():
        raise ValueError(f'Missing extracted DICOM directory: {root}')
    locations = defaultdict(list)

    def report_error(error):
        raise error  # An unreadable branch could contain a second copy of a selected series.

    for parent, directories, _ in os.walk(root, onerror=report_error):
        for name in directories:
            if re.fullmatch(r'[Ii]?[0-9]+', name):
                iid = image_id(name)
                if iid in ids:
                    path = Path(parent) / name
                    # A bare number can also name a delivery batch above the participant.
                    if name.isdigit() and not any(PARTICIPANT.fullmatch(part) for part in
                                                  (root.name, *path.parent.relative_to(root).parts)):
                        continue
                    locations[iid].append(path)
    return locations


def check_source_path(root, src, row):
    """Identify the participant and scan date within the supplied download tree."""
    parts = (root.name, *src.parent.relative_to(root).parts)
    participants = {part for part in parts if PARTICIPANT.fullmatch(part)}
    if src.resolve() != src or participants != {row['PTID']}:
        raise HeldSeries('Source path is redirected or its participant identity disagrees with Stage 1')
    dates = set()
    for part in parts[parts.index(row['PTID']) + 1:]:
        try:
            dates.add(scan_date(part.split('_', 1)[0]))
        except ValueError:
            continue  # Series names and download wrappers can occur at any depth.
    if dates != {row['MRI_STUDY_DATE']}:
        raise HeldSeries('Missing, conflicting or mismatched acquisition date in the source path')


def snapshot_series(src, inputs, row):
    """Stage the exact bytes to convert and check every instance against the source registry."""
    inputs.mkdir()
    evidence = []
    instances = set()
    for path in sorted(src.rglob('*')):
        if any(p.startswith('.') for p in path.relative_to(src).parts) or path.name.upper() == 'DICOMDIR':
            continue
        if path.is_symlink():
            raise HeldSeries('Unexpected symbolic link in the source series')
        if path.is_dir() and re.fullmatch(r'[Ii][0-9]+', path.name):
            raise HeldSeries('Nested Image ID folder inside the source series')
        if not path.is_file() or path.suffix.lower() in ('.txt', '.xml', '.json', '.csv'):
            continue
        staged = inputs / f'{len(evidence):07}.dcm'
        shutil.copyfile(path, staged)
        try:
            header = pydicom.dcmread(staged, stop_before_pixels=True, specific_tags=HEADER_TAGS, force=True)
            uid = str(header.SeriesInstanceUID or '')
            instance = str(header.SOPInstanceUID or '')
            dates = {scan_date(str(header[k].value)[:8]) for k in
                     ('StudyDate', 'AcquisitionDate', 'AcquisitionDateTime') if k in header and header[k].value}
        except (AttributeError, ValueError, EOFError) as exc:
            raise HeldSeries(f'Unreadable DICOM identity in {path.name}') from exc
        if (header.get('Modality') != 'MR' or uid != row['SERIES_UID'] or not uid or not header.SeriesInstanceUID.is_valid
                or not instance or not header.SOPInstanceUID.is_valid or instance in instances):
            raise HeldSeries('DICOM modality, series UID or unique instance identity disagrees')
        if dates and dates != {row['MRI_STUDY_DATE']}:
            raise HeldSeries('DICOM date differs from Stage 1')
        patient = re.fullmatch(r'(?:ADNI[_-]?)?(\d{3})_?S_?(\d{4,})', str(header.get('PatientID', '')), re.I)
        if patient and '_S_'.join(patient.groups()) != row['PTID']:
            raise HeldSeries('DICOM participant differs from Stage 1')
        filename_id = re.search(r'(?:^|_)I(\d+)(?:\.|$)', path.name, re.I)
        if filename_id and image_id(filename_id[1]) != row['IMAGE_ID']:
            raise HeldSeries('DICOM filename Image ID differs from its IDA folder')
        instances.add(instance)
        evidence.append(dict(file=str(path.relative_to(src)), sop_instance_uid=instance, sha256=sha(staged)))
    if not evidence:
        raise HeldSeries('No DICOM instances')
    return evidence


def validate_image(nii, meta, row):
    """Check the converted image and acquisition metadata against the selected series."""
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
        meta.update(SeriesInstanceUID=row['SERIES_UID'], ImageID=row['IMAGE_ID'])
        if row['MODALITY'] == 'EPI':
            tr = float(meta.get('RepetitionTime', 0))
            if shape[3] < 2 or not math.isfinite(tr) or tr <= 0:
                raise HeldSeries('Resting BOLD needs multiple volumes and a positive repetition time')
            meta['TaskName'] = 'rest'
        return meta
    except (nib.filebasedimages.ImageFileError, ValueError, TypeError) as exc:
        raise HeldSeries(str(exc)) from exc


def convert_one(exe, src, row, work, logs, dataset, stem):
    inputs, products = work / 'inputs', work / 'outputs'
    files = snapshot_series(src, inputs, row)
    products.mkdir()
    options = ['-g', 'i', '-b', 'y', '-ba', 'y', '-z', 'y', '-w', '2', '-f', '%j']
    with (logs / ('I' + row['IMAGE_ID'] + '.log')).open('w') as log:
        result = subprocess.run([exe, *options, '-o', products, inputs], stdout=log, stderr=subprocess.STDOUT)
    if result.returncode:
        raise HeldSeries(f'dcm2niix exited with code {result.returncode}')
    images = list(products.glob('*.nii*'))
    if len(images) != 1 or not images[0].name.endswith('.nii.gz') or list(products.glob('*.bv*')):
        raise HeldSeries('Expected one compressed MR image; review split, diffusion or missing outputs')
    nii = images[0]
    sidecar = nii.with_suffix('').with_suffix('.json')
    # %j is read independently by dcm2niix from the input DICOMs.
    if (not re.fullmatch(re.escape(row['SERIES_UID']) + r'(?:_[A-Za-z0-9_-]+)?', nii.name[:-7])
            or set(products.glob('*.json')) != {sidecar}):
        raise HeldSeries('Converter output UID or matching sidecar is ambiguous')
    try:
        meta = json.loads(sidecar.read_text())
    except ValueError as exc:
        raise HeldSeries('Invalid converter sidecar JSON') from exc
    save(sidecar, validate_image(nii, meta, row))
    source_record = logs / ('I' + row['IMAGE_ID'] + '.json')
    save(source_record, dict(image_id=row['IMAGE_ID'], source_dir=str(src), series_uid=row['SERIES_UID'],
                             options=options, instances=files))
    output = dataset / (str(stem) + '.nii.gz')
    output.parent.mkdir(parents=True, exist_ok=True)
    nii.rename(output)
    json_output = sidecar.rename(dataset / (str(stem) + '.json'))
    return dict(SOURCE_PTID=row['PTID'], STUDY_DATE=row['MRI_STUDY_DATE'], MODALITY=row['MODALITY'],
                SOURCE_IMAGE_ID=row['IMAGE_ID'], SERIES_UID=row['SERIES_UID'],
                NIFTI_SHA256=sha(output), CONVERTED_JSON_SHA256=sha(json_output), DICOM_MANIFEST_SHA256=sha(source_record))


def original_stem(row):
    ptid, modality = row['PTID'], row['MODALITY']
    filename = f"{ptid}_{modality}_{row['MRI_STUDY_DATE']}_I{row['IMAGE_ID']}"
    return Path(ptid, modality, filename)


def bids_stems(rows):
    counts = Counter()
    for row in rows:
        sub = 'sub-ADNI' + row['PTID'].replace('_', '')
        ses = 'ses-' + row['MRI_STUDY_DATE'].replace('-', '')
        modality = row['MODALITY']
        counts[sub, ses, modality] += 1
        run = f'run-{counts[sub, ses, modality]:02d}'
        leaf = f'{sub}_{ses}_task-rest_{run}_bold' if modality == 'EPI' else f'{sub}_{ses}_{run}_T1w'
        yield sub, ses, Path(sub, ses, 'func' if modality == 'EPI' else 'anat', leaf)


def pair_mapping(proof, rows):
    """Validate the receipt-bound Stage 1 mapping against the actual acquisitions."""
    if proof.get('kind') != SELECTION_VERSION:
        return None
    mapping = read(proof['outputs']['mapping']['path'], MAPPING_FIELDS)
    sources = {r['IMAGE_ID']: r for r in rows}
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


def pair_stem(pair, modality):
    sub, ses = pair['bids_subject_id'], pair['bids_session_id']
    folder, suffix = ('func', 'task-rest_bold') if modality == 'EPI' else ('anat', 'T1w')
    return Path(sub, ses, folder, f'{sub}_{ses}_{suffix}')


def conversion_stems(rows, mapping):
    if mapping is None:
        yield from bids_stems(rows)
    else:
        for row in rows:
            yield '', '', Path('.acquisitions', 'I' + row['IMAGE_ID'])


def publish_pairs(dataset, mapping, evidence, audits):
    """Publish both images of each complete session and account for every selected pair."""
    records = {record['SOURCE_IMAGE_ID']: record for record in evidence}
    outcomes = {audit['IMAGE_ID']: audit for audit in audits}
    published, reports = [], []
    scans = defaultdict(list)
    keys = ('epi_image_id', 't1_image_id')
    remaining = Counter(image_id(pair[key]) for pair in mapping
                        if all(image_id(pair[k]) in records for k in keys) for key in keys)
    for pair in mapping:
        ids = [image_id(pair[key]) for key in keys]
        complete = all(iid in records for iid in ids)
        for iid in ids:
            audit = {**outcomes[iid], 'bids_session_id': pair['bids_session_id'], 'bids_nifti': ''}
            reports.append(audit)
            if not complete:
                if iid in records:
                    audit.update(status='held', reason='Paired acquisition missing or held.')
                continue
            record = records[iid]
            source = dataset / record['BIDS_NIFTI']
            stem = pair_stem(pair, record['MODALITY'])
            relative = stem.with_suffix('.nii.gz')
            target = dataset / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            remaining[iid] -= 1
            install = shutil.copyfile if remaining[iid] else os.replace
            install(source, target)
            install(source.with_suffix('').with_suffix('.json'), dataset / stem.with_suffix('.json'))
            audit['bids_nifti'] = str(relative)
            published.append({**record, 'BIDS_NIFTI': str(relative)})
            sub, ses = relative.parts[:2]
            scans[sub, ses].append({'filename': str(relative.relative_to(Path(sub, ses)))})
    staging = dataset / '.acquisitions'
    if staging.is_dir():
        shutil.rmtree(staging)
    return published, reports, scans


def philips_repairs(dataset, proof, records, nfq_path, *, recorded=None):
    """Prepare or replay only a mapped EPI's missing SliceTiming from a pinned Stage 1 NFQ table."""
    timing = import_module('03-bids.code._02_04_insert_philips_slicetiming')
    if proof.get('kind') != SELECTION_VERSION:
        raise ValueError('Philips timing repair requires a paired Stage 1 selection.')
    qc = binding.read_json(proof['inputs']['source_qc_receipt']['path'])
    nfq_path = Path(nfq_path).expanduser().resolve()
    digest = sha(nfq_path)
    if qc['inputs_sha256'].get(str(nfq_path)) != digest:
        raise ValueError('Philips timing table differs from the Stage 1 QC input.')
    index = timing.load_metadata_index(nfq_path, ['Philips'])
    pairs = {p['epi_image_id'][1:]: p for p in pair_mapping(proof, selected_rows(proof))}
    repairs = {}
    for record in records:
        if record['MODALITY'] != 'EPI':
            continue
        iid = record['SOURCE_IMAGE_ID']
        entry = recorded['repairs'].get(iid) if recorded is not None else None
        if recorded is not None and entry is None:
            continue
        pair = pairs[iid]
        stem = pair_stem(pair, 'EPI')
        if str(stem.with_suffix('.nii.gz')) != record['BIDS_NIFTI']:
            raise ValueError('Philips repair path differs from the selected pair.')
        sidecar = dataset / stem.with_suffix('.json')
        original = dataset / EVIDENCE / 'series' / f'I{iid}.before-timing.json'
        source = original if entry else sidecar
        if source.resolve() != source:
            raise ValueError('Redirected Philips sidecar.')
        raw = source.read_bytes()
        before = hashlib.sha256(raw).hexdigest()
        if before != (entry['original_json_sha256'] if entry else record['CONVERTED_JSON_SHA256']):
            raise ValueError('Original Philips sidecar changed.')
        meta = json.loads(raw)
        if not entry and meta.get('PhaseEncodingDirection') not in ('i', 'i-', 'j', 'j-', 'k', 'k-'):
            continue  # Binding records the unverified direction and holds only this pair.
        if 'philips' not in str(meta.get('Manufacturer', '')).lower() or meta.get('SliceTiming'):
            if entry:
                raise ValueError('Unexpected repair of an existing timing or non-Philips scan.')
            continue
        uid, day = record['SERIES_UID'], pair['epi_date']
        if (not uid or meta.get('SeriesInstanceUID') != uid or meta.get('ImageID') != iid
                or record['STUDY_DATE'] != day):
            raise ValueError('Philips Image ID, date or series UID differs from the mapped scan.')
        rid = int(pair['subject_id'].split('_')[-1])
        matches = [r for r in index.get((rid, day.replace('-', '')), []) if r.scan_date == day and r.series_uid == uid]
        nfq, reason = timing.choose_record(matches, str(meta.get('SeriesNumber', '')).strip() or None,
                                           None, None, 0.1, series_uid=uid, scan_date=day)
        if nfq is None:
            raise ValueError(f'No unique NFQ timing for I{iid}: {reason}')
        if (not math.isfinite(nfq.tr_s) or nfq.tr_s <= 0 or abs(nfq.tr_s - meta['RepetitionTime']) > 0.1):
            raise ValueError('Philips NFQ and BOLD repetition times disagree.')
        updated = {**meta, 'SliceTiming': nfq.rel_times}
        binding.inspect_header(dataset / record['BIDS_NIFTI'], updated, 'EPI')
        if entry:
            if binding.read_json(sidecar) != updated:
                raise ValueError('Philips sidecar differs from the verified NFQ repair.')
        else:
            original.write_bytes(raw)
            save(sidecar, updated)
        after = sha(sidecar)
        record['CONVERTED_JSON_SHA256'] = after
        repairs[iid] = dict(original_json_sha256=before, repaired_json_sha256=after, nfq_row=nfq.source_row)
    result = dict(path=str(nfq_path), sha256=digest, repairs=repairs)
    if sha(nfq_path) != digest or (recorded is not None and result != recorded):
        raise ValueError('Philips NFQ input or repair evidence changed.')
    return result


def write_bids_metadata(dataset, scans, generators, *, paired=False):
    for (sub, ses), files in scans.items():
        write(dataset / sub / ses / f'{sub}_{ses}_scans.tsv', files)
    save(dataset / 'dataset_description.json', dict(Name='ADNI resting-state study', BIDSVersion='1.10.0',
         DatasetType='raw', GeneratedBy=generators))
    if paired:
        subjects = sorted({sub for sub, _ in scans})
        write(dataset / 'participants.tsv', [{'participant_id': s} for s in subjects], ['participant_id'])
        (dataset / 'README').write_text(
            'Each session contains the Stage 1 selected resting BOLD and T1w, identified by both ADNI Image IDs. '
            'See the private study metadata/bids_session_mapping.tsv for the two acquisition dates and visits.\n')
        return
    (dataset / 'README').write_text(
        'Private ADNI structural T1w and resting-state BOLD acquisitions. Sessions use the original scan date. '
        'Repeat acquisitions within a modality and session are ordered by Image ID. The table '
        'sourcedata/conversion/conversion-audit.tsv links each selected ID to its conversion outcome.\n')


def write_evidence(out, rows_evidence, audits, hash_fields, audit_fields, receipt, selection_hash, **provenance):
    write(out / 'conversion-hashes.csv', rows_evidence, hash_fields)
    write(out / 'conversion-audit.tsv', audits, audit_fields)
    save(out / 'conversion.json', dict(selection=str(receipt) if receipt else None, selection_sha256=selection_hash,
         evidence_sha256=sha(out / 'conversion-hashes.csv'), audit_sha256=sha(out / 'conversion-audit.tsv'),
         **provenance))


def convert(receipt, dicom, destination, *, original=False, philips_nfq=None, mayo_qc=None):
    selection_hash = sha(receipt)
    proof = binding.proof_files(receipt)
    if philips_nfq and (original or proof.get('kind') != SELECTION_VERSION):
        raise ValueError('--philips-nfq applies when preparing a new mapped BIDS dataset.')
    rows = selected_rows(proof)
    mapping = pair_mapping(proof, rows) if not original else None
    if mayo_qc:
        verify_mayo_source(mayo_qc, proof, mapping)
    new_output(destination, [dicom, receipt.parent])
    exe = shutil.which('dcm2niix')
    if not exe:
        raise ValueError('Install dcm2niix and put its executable on PATH.')
    version = subprocess.run([exe, '--version'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    match = re.search(r'v?1\.0\.\d{8}', version.stdout)
    if not match:
        raise ValueError('Could not identify the installed dcm2niix version.')
    locations = source_index(dicom, {r['IMAGE_ID'] for r in rows})
    uids = Counter(r['SERIES_UID'] for r in rows)
    path_field = 'ORIGINAL_NIFTI' if original else 'BIDS_NIFTI'
    hash_fields = ORIGINAL_HASH_FIELDS if original else HASH_FIELDS
    audit_fields = [*AUDIT_FIELDS[:-1], path_field.lower(), 'dicom_source_dirs']
    evidence, audits = [], []
    scans = defaultdict(list)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix='.adni-convert-') as tmp:
        dataset = Path(tmp) / 'dataset'
        logs = dataset / EVIDENCE / 'series'
        logs.mkdir(parents=True)
        for row, (sub, ses, bids_stem) in zip(rows, conversion_stems(rows, mapping), strict=True):
            iid = row['IMAGE_ID']
            stem = original_stem(row) if original else bids_stem
            report = {key: row[key] for key in AUDIT_FIELDS[:5]}
            report.update(status='held', reason='')
            report[path_field.lower()] = ''
            matches = locations[iid]
            report['dicom_source_dirs'] = json.dumps([str(p) for p in sorted(matches)], ensure_ascii=False)
            audits.append(report)
            try:
                if not matches:
                    report['status'] = 'missing_dicom'
                    raise HeldSeries('Selected Image ID was not found in the download')
                if len(matches) != 1:
                    raise HeldSeries('Multiple source folders for the same Image ID')
                src = matches[0]
                check_source_path(dicom, src, row)
                if not row['SERIES_UID'] or uids[row['SERIES_UID']] != 1:
                    raise HeldSeries('Stage 1 series UID missing or ambiguous')
                with TemporaryDirectory(dir=tmp) as work:
                    record = convert_one(exe, src, row, Path(work), logs, dataset, stem)
            except HeldSeries as exc:
                report['reason'] = str(exc)
                continue
            relative = str(stem) + '.nii.gz'
            record[path_field] = relative
            evidence.append(record)
            report['status'] = 'converted'
            report[path_field.lower()] = relative
            if not original and mapping is None:
                scans[sub, ses].append({'filename': str(Path(relative).relative_to(Path(sub, ses)))})
        if mapping is not None:
            evidence, audits, scans = publish_pairs(dataset, mapping, evidence, audits)
            audit_fields.append('bids_session_id')
        if not original:
            write_bids_metadata(dataset, scans, [{'Name': GENERATOR}, {'Name': 'dcm2niix', 'Version': match.group()}],
                                paired=mapping is not None)
        phase = phase_repairs(dataset, dataset / EVIDENCE, proof, evidence) if mayo_qc else None
        repairs = philips_repairs(dataset, proof, evidence, philips_nfq) if philips_nfq else None
        write_evidence(dataset / EVIDENCE, evidence, audits, hash_fields, audit_fields, receipt, selection_hash,
                       executable=exe, version=match.group(), phase_encoding=phase, philips_nfq=repairs,
                       session_scheme='image_ids' if mapping is not None else None)
        binding.proof_files(receipt)
        if sha(receipt) != selection_hash or destination.exists():
            raise ValueError('Selection changed or output already exists. Use a fresh conversion directory.')
        dataset.rename(destination)
    return len({r['SOURCE_IMAGE_ID'] for r in evidence}), len(rows)


def convert_images(args, bids_root, nifti_dir, selection):
    from support.start._study import save_handoff, selection_receipt

    writing_nifti = args.action == 'nifti'
    destination = nifti_dir if writing_nifti else bids_root
    options = dict(philips_nfq=args.philips_nfq, mayo_qc=args.mayo_qc)
    if writing_nifti or args.dicom:
        receipt, _ = selection_receipt(args.study, selection)
        dicom = (args.dicom or args.study / 'LONI_download/sourcedata').expanduser().resolve()
        done, total = convert(receipt, dicom, destination, original=writing_nifti, **options)
    else:
        from_nifti = import_module('03-bids.code._02_25_original_to_bids')
        done, total = from_nifti.convert_original_to_bids(selection, nifti_dir, destination, **options)
    audit = destination / EVIDENCE / 'conversion-audit.tsv'
    for row in read(audit):
        if row['status'] != 'converted':
            image = {'epi' if row['MODALITY'] == 'EPI' else 't1': row['IMAGE_ID']}
            args.errors.add(row['reason'], status='Held', subject=row['PTID'],
                            session=row.get('bids_session_id', ''), evidence=audit, **image)
    print(f'Converted {done}/{total} Image IDs. See {audit}')
    if done != total:
        raise ValueError('Some images are held or missing. Review the conversion audit.')
    save_handoff(args.study, args.action, destination, destination / EVIDENCE / 'conversion.json')


def verify_conversion(dataset, receipt):
    directory = dataset / EVIDENCE
    run = binding.read_json(directory / 'conversion.json')
    hashes = directory / 'conversion-hashes.csv'
    if run.get('source_layout') == 'Original' and not run.get('selection_sha256'):
        raise ValueError('BIDS was organized without a Stage 1 selection. Convert the NIfTI files into a fresh '
                         'BIDS directory with the selection receipt before binding.')
    if (sha(receipt) != run['selection_sha256'] or sha(hashes) != run['evidence_sha256']
            or sha(directory / 'conversion-audit.tsv') != run['audit_sha256']):
        raise ValueError('Direct conversion evidence or selection receipt changed.')
    evidence = read(hashes, HASH_FIELDS)
    phase = run.get('phase_encoding')
    if phase and phase['repairs']:
        phase_repairs(dataset, directory, binding.proof_files(receipt), evidence,
                      recorded=phase, timing=run.get('philips_nfq'))
    if run.get('philips_nfq'):
        audit = run['philips_nfq']
        # Re-read the Stage 1 NFQ row and reproduce the only allowed metadata change.
        philips_repairs(dataset, binding.proof_files(receipt), [dict(r) for r in evidence], audit['path'], recorded=audit)
    for row in evidence:
        iid = image_id(row['SOURCE_IMAGE_ID'])
        output = dataset / row['BIDS_NIFTI']
        if not output.resolve().is_relative_to(dataset.resolve()) or not output.is_file():
            raise ValueError('Recorded BIDS file is missing or moved for I' + iid)
        meta = binding.read_json(output.with_suffix('').with_suffix('.json'))
        if meta.get('ImageID') != iid or meta.get('SeriesInstanceUID', '') != row['SERIES_UID']:
            raise ValueError('Image ID or series UID changed at the recorded BIDS path for I' + iid)
        if run.get('session_scheme') == 'image_ids':
            if sha(output) != row['NIFTI_SHA256'] or sha(output.with_suffix('').with_suffix('.json')) != row['CONVERTED_JSON_SHA256']:
                raise ValueError('Image or sidecar changed at the recorded pair path for I' + iid)
        if run.get('source_layout') == 'Original':
            if run.get('session_scheme') != 'image_ids' and sha(output) != row['NIFTI_SHA256']:
                raise ValueError('Original-to-BIDS image changed for I' + iid)
            if not row['DICOM_MANIFEST_SHA256']:
                continue  # An externally prepared Original pair has no DICOM instance manifest.
        path = directory / 'series' / ('I' + iid + '.json')
        if sha(path) != row['DICOM_MANIFEST_SHA256']:
            raise ValueError('DICOM source evidence changed for I' + iid)
        source = binding.read_json(path)
        if (source['image_id'], source['series_uid']) != (iid, row['SERIES_UID']) or not source['instances']:
            raise ValueError('DICOM source identity differs for I' + iid)
    return hashes
