"""Build Image ID sessions from NIfTI and JSON paths. Keep the source bytes intact."""
from collections import defaultdict
from contextlib import suppress
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
import gzip
import hashlib
import json
import math
import os
import re
import zlib

import nibabel as nib
from pydicom.uid import RE_VALID_UID

from support.pipeline._shared import REPO, new_output, read, read_json, sha
from support.start._study import save_handoff

conversion = import_module('🔴03-bids.code._02_03_convert_dicom')
AUDIT_FIELDS = conversion.AUDIT_FIELDS
EVIDENCE = conversion.EVIDENCE
HeldSeries = conversion.HeldSeries
original_stem = conversion.original_stem
validate_image = conversion.validate_image
SUFFIXES = ('.nii.gz', '.json')


def has_participants(root):
    return root.is_dir() and not root.is_symlink() and any(
        conversion.PARTICIPANT.fullmatch(path.name) and path.is_dir() for path in root.iterdir())


def discover_rows(original):
    """Index complete and incomplete pairs by the acquisition identity in the file names."""
    pattern = re.compile(r'(\d{3}_S_\d{4,})_(EPI|T1)_(\d{4}-\d{2}-\d{2})_I(0|[1-9]\d*)')
    by_id = {}
    for path in original.glob('*/*/*'):
        if path.parent.name not in ('EPI', 'T1') or path.name.startswith('.'):
            continue
        if not path.name.endswith(SUFFIXES):
            continue
        stem = path.name.removesuffix('.nii.gz') if path.name.endswith('.nii.gz') else path.stem
        match = pattern.fullmatch(stem)
        if not match or path.parent.parts[-2:] != match.groups()[:2]:
            raise ValueError(f'File name disagrees with the expected participant/modality layout: {path}')
        ptid, modality, day, iid = match.groups()
        row = dict(PTID=ptid, MODALITY=modality, MRI_STUDY_DATE=conversion.scan_date(day), IMAGE_ID=iid,
                   DOWNLOAD_TIER='', SERIES_UID=None)
        if by_id.setdefault(iid, row) != row:
            raise ValueError(f'Multiple NIfTI acquisitions for Image ID I{iid}')
    if not by_id:
        raise ValueError(f'No NIfTI/JSON acquisitions found in {original}')
    return sorted(by_id.values(), key=lambda r: (r['PTID'], r['MRI_STUDY_DATE'], r['MODALITY'], int(r['IMAGE_ID'])))


def managed_records(original):
    directory = original / EVIDENCE
    if not directory.exists() and not directory.is_symlink():
        return None, None
    manifest = directory / 'conversion.json'
    hashes = directory / 'conversion-hashes.csv'
    audit = directory / 'conversion-audit.tsv'
    if any(p.resolve() != p or not p.is_file() for p in (manifest, hashes, audit)):
        raise ValueError('Incomplete or redirected Original conversion evidence')
    run = read_json(manifest)
    if sha(hashes) != run['evidence_sha256'] or sha(audit) != run['audit_sha256']:
        raise ValueError('Step 2 conversion evidence changed')
    records = read(hashes, conversion.ORIGINAL_HASH_FIELDS)
    indexed = {r['SOURCE_IMAGE_ID']: r for r in records}
    if len(records) != len(indexed):
        raise ValueError('Duplicate Image ID in Original conversion evidence')
    return indexed, run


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


def filename_pairs(rows):
    """Resolve only pairs determined by participant, date and the files present."""
    participants = defaultdict(list)
    for row in rows:
        participants[row['PTID']].append(row)
    for ptid, scans in participants.items():
        bold = [row for row in scans if row['MODALITY'] == 'EPI']
        t1 = [row for row in scans if row['MODALITY'] == 'T1']
        if not bold or not t1:
            raise ValueError(f'Both EPI and T1 are required for {ptid}')
        if len(t1) == 1:
            for epi in bold:
                yield epi, t1[0]
            continue
        by_date = {row['MRI_STUDY_DATE']: row for row in t1}
        if len(by_date) != len(t1):
            raise ValueError(f'Ambiguous T1 images on the same date for {ptid}')
        unmatched = []
        used = set()
        for epi in bold:
            day = epi['MRI_STUDY_DATE']
            if day in by_date:
                used.add(day)
                yield epi, by_date[day]
            else:
                unmatched.append(epi)
        remaining = by_date.keys() - used
        if len(unmatched) == len(remaining) == 1:
            yield unmatched[0], by_date[remaining.pop()]
        elif unmatched or remaining:
            raise ValueError(f'Cannot uniquely pair all EPI and T1 files for {ptid}')


def fingerprint(path):
    info = path.stat()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def source_files(original, rows, dataset):
    """Check all file pairs and carry forward any Step 2 provenance by Image ID."""
    managed, step2 = managed_records(original)
    if managed is not None and set(managed) != {row['IMAGE_ID'] for row in rows}:
        raise ValueError('Participant files differ from the Step 2 conversion evidence')
    device = dataset.stat().st_dev
    files, sources = {}, {}
    for row in rows:
        iid = row['IMAGE_ID']
        stem = original_stem(row)
        image, sidecar = (original / stem.with_suffix(ext) for ext in SUFFIXES)
        for path in (image, sidecar):
            if not path.is_file() or path.resolve() != path:
                raise ValueError(f'Missing or redirected NIfTI/JSON file: {path}')
            files[path] = fingerprint(path)
            if files[path][0] != device:
                raise ValueError('Renaming requires the same filesystem for inputs and BIDS')
        nifti_hash, json_hash = sha(image), sha(sidecar)
        meta = read_json(sidecar)
        if not isinstance(meta, dict):
            raise ValueError(f'Expected a JSON object: {sidecar}')
        uid = meta.get('SeriesInstanceUID', '')
        record = managed[iid] if managed is not None else None
        relative = image.relative_to(original)
        if record is not None:
            path, data = validate_dicom_record(original, dict(row, SERIES_UID=uid), record, relative,
                                               nifti_hash, json_hash)
            (dataset / path).parent.mkdir(parents=True, exist_ok=True)
            (dataset / path).write_bytes(data)
        sources[iid] = dict(SOURCE_PTID=row['PTID'], STUDY_DATE=row['MRI_STUDY_DATE'], MODALITY=row['MODALITY'],
                            SOURCE_IMAGE_ID=iid, SERIES_UID=uid, NIFTI_SHA256=nifti_hash,
                            ORIGINAL_NIFTI=str(relative), ORIGINAL_JSON_SHA256=json_hash,
                            CONVERTED_JSON_SHA256=json_hash,
                            DICOM_MANIFEST_SHA256=record['DICOM_MANIFEST_SHA256'] if record else '')
    return files, sources, step2


def prepare_layout(original, dataset, pairs, sources, step2):
    """Write dataset-level metadata and plan the two paths for every image."""
    scans = defaultdict(list)
    moves, records, audits = [], [], []
    for epi, t1 in pairs:
        sub = 'sub-' + epi['PTID'].replace('_', '')
        ses = conversion.pair_session_id(epi['IMAGE_ID'], t1['IMAGE_ID'])
        pair = dict(bids_subject_id=sub, bids_session_id=ses)
        for row in (epi, t1):
            stem = conversion.pair_stem(pair, row['MODALITY'])
            (dataset / stem.parent).mkdir(parents=True)
            for ext in SUFFIXES:
                moves.append((original / original_stem(row).with_suffix(ext), stem.with_suffix(ext)))
            image = stem.with_suffix('.nii.gz')
            scans[sub, ses].append(dict(filename=str(image.relative_to(Path(sub, ses)))))
            records.append(dict(sources[row['IMAGE_ID']], BIDS_NIFTI=str(image)))
            audits.append(dict({key: row[key] for key in AUDIT_FIELDS[:5]}, status='converted', reason='',
                               bids_nifti=str(image), bids_session_id=ses))
    conversion.write_bids_metadata(dataset, scans, [{'Name': conversion.GENERATOR}], paired=True)
    task = dataset / 'task-rest_bold.json'
    conversion.save(task, {'TaskName': 'rest'})
    directory = dataset / EVIDENCE
    directory.mkdir(parents=True, exist_ok=True)
    conversion.write_evidence(directory, records, audits,
                              [*conversion.HASH_FIELDS, 'ORIGINAL_NIFTI', 'ORIGINAL_JSON_SHA256'],
                              [*AUDIT_FIELDS, 'bids_session_id'], None, None,
                              source_layout='Renamed', session_scheme='image_ids', original=str(original),
                              step2=step2, task_metadata_sha256=sha(task))
    return moves


def mapping_path(study, destination):
    folder = study / 'metadata'
    path = folder / 'bids_path_mapping.json'
    if path.exists() or path.is_symlink():
        if (destination == study / 'bids' or not (study / '02-bids/current.json').is_file()
                or path.is_symlink() or not path.is_file()):
            raise ValueError(f'Path mapping already exists: {path}')
        index = 2
        while path.exists() or path.is_symlink():
            path = folder / f'bids_path_mapping-{index}.json'
            index += 1
    return path


def write_mapping(path, study, moves):
    def name(file):
        return str(file.relative_to(study) if file.is_relative_to(study) else file)

    entries = [dict(original=name(src), bids=name(dst)) for src, dst in moves]
    path.parent.mkdir(mode=0o700, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        try:
            json.dump({'files': entries}, stream, indent=2, ensure_ascii=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            path.unlink()
            raise


def move_files(study, destination, moves, files, mapping):
    """Keep the mapping if any recovery fails. Never overwrite a restored path."""
    first = {}
    completed = []
    try:
        for src, dst in moves:
            current = first.get(src, src)
            if (current.resolve() != current or fingerprint(current) != files[src]
                    or dst.resolve() != dst or dst.exists()):
                raise ValueError(f'Input or destination changed before rename: {src}')
            if src in first:
                dst.hardlink_to(current)  # One T1 may be shared across several BOLD sessions.
            else:
                src.rename(dst)
                first[src] = dst
            completed.append((src, dst))
        save_handoff(study, 'convert', destination, destination / EVIDENCE / 'conversion.json')
    except BaseException:
        for src, dst in reversed(completed):
            if (dst.resolve() != dst or fingerprint(dst) != files[src]
                    or src.resolve() != src or src.exists()):
                raise RuntimeError(f'Automatic recovery blocked. Preserve both folders and {mapping}')
            if dst == first[src]:
                dst.rename(src)
            else:
                dst.unlink()
        raise


def layout_files(root):
    return {p.relative_to(root): fingerprint(p) for p in root.rglob('*') if p.is_file() or p.is_symlink()}


def rename_to_bids(study, original, destination):
    if not original.is_dir() or original.resolve() != original or original.is_relative_to(REPO):
        raise ValueError(f'Missing or redirected participant folder: {original}')
    if destination.resolve() != destination or destination.is_symlink():
        raise ValueError('Use a new BIDS destination without symbolic links')
    rows = discover_rows(original)
    pairs = list(filename_pairs(rows))
    new_output(destination, {original / row['PTID'] for row in rows} if original == study else [original])
    mapping = mapping_path(study, destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix='.adni-bids-') as tmp:
        dataset = Path(tmp) / 'metadata-only'
        dataset.mkdir(mode=0o700)
        files, sources, step2 = source_files(original, rows, dataset)
        plan = prepare_layout(original, dataset, pairs, sources, step2)
        moves = [(src, destination / relative) for src, relative in plan]
        generated = layout_files(dataset)
        write_mapping(mapping, study, moves)
        try:
            if destination.exists() or destination.is_symlink():
                raise ValueError('BIDS destination already exists')
            dataset.rename(destination)
            move_files(study, destination, moves, files, mapping)
        except BaseException:
            if not dataset.exists():
                # Only return the generated metadata to temporary cleanup after a complete rollback.
                if layout_files(destination) != generated:
                    raise RuntimeError(f'Preserve both folders for recovery using {mapping}')
                destination.rename(dataset)
            mapping.unlink()
            raise
    folders = {p.parent for p in files} | {p.parent.parent for p in files}
    for folder in sorted(folders, key=lambda p: len(p.parts), reverse=True):
        with suppress(OSError):
            folder.rmdir()
    return len(rows), mapping
