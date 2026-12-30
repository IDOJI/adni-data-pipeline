"""Build Image ID sessions and preserve the original NIfTI and JSON bytes."""
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import re
import shutil

from support.pipeline import _scan_contract as conversion
from support.pipeline._participant_metadata import paired_metadata, participant_records
from support.pipeline._shared import REPO, new_output, read, read_json, resident, sha, write
from support.start._events import ExecutionEvents
from support.start._study import read_handoff, save_handoff

AUDIT_FIELDS = conversion.AUDIT_FIELDS
EVIDENCE = conversion.EVIDENCE
original_stem = conversion.original_stem
SUFFIXES = ('.nii.gz', '.json')


def has_participants(root):
    return root.is_dir() and not root.is_symlink() and any(
        conversion.PARTICIPANT.fullmatch(path.name) and path.is_dir() for path in root.iterdir())


def discover_rows(original, events=None):
    """Index complete and incomplete pairs by the acquisition identity in the file names."""
    pattern = re.compile(r'(\d{3}_S_\d{4,})_(EPI|T1)_(\d{4}-\d{2}-\d{2})_I(0|[1-9]\d*)')
    by_id = {}
    for path in original.glob('*/*/*'):
        if events is not None:
            events.checkpoint()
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
    if (not isinstance(run, dict) or sha(hashes) != run.get('evidence_sha256')
            or sha(audit) != run.get('audit_sha256')):
        raise ValueError('Step 2 conversion evidence changed')
    records = read(hashes, conversion.ORIGINAL_HASH_FIELDS)
    indexed = {r['SOURCE_IMAGE_ID']: r for r in records}
    if len(records) != len(indexed):
        raise ValueError('Duplicate Image ID in Original conversion evidence')
    audits = read(audit, ('IMAGE_ID', 'status'))
    if any(row['status'] != 'converted' for row in audits):
        raise ValueError('Step 2 has held or missing scans. Review the conversion audit.')
    if sorted(row['IMAGE_ID'] for row in audits) != sorted(indexed):
        raise ValueError('Step 2 conversion audit and image records disagree')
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


def source_files(original, rows, dataset, events):
    """Check all file pairs and carry forward any Step 2 provenance by Image ID."""
    managed, step2 = managed_records(original)
    if managed is not None and set(managed) != {row['IMAGE_ID'] for row in rows}:
        raise ValueError('Participant files differ from the Step 2 conversion evidence')
    files, sources, sidecars = {}, {}, {}
    for number, row in enumerate(rows, 1):
        iid = row['IMAGE_ID']
        stem = original_stem(row)
        image, sidecar = (original / stem.with_suffix(ext) for ext in SUFFIXES)
        for path in (image, sidecar):
            events.checkpoint()
            if path.resolve() != path or not resident(path):
                raise ValueError(f'Missing or redirected NIfTI/JSON file: {path}')
            files[path] = fingerprint(path)
        nifti_hash = sha(image)
        events.checkpoint()
        raw_json = sidecar.read_bytes()
        json_hash = hashlib.sha256(raw_json).hexdigest()
        meta = json.loads(raw_json)
        if not isinstance(meta, dict):
            raise ValueError(f'Expected a JSON object: {sidecar}')
        sidecars[iid] = meta
        record = managed[iid] if managed is not None else None
        uid = record['SERIES_UID'] if record else meta.get('SeriesInstanceUID', '')
        if record and meta.get('SeriesInstanceUID', uid) != uid:
            raise ValueError(f'Step 2 series UID differs from the sidecar for I{iid}')
        relative = image.relative_to(original)
        if record is not None:
            path, data = validate_dicom_record(original, dict(row, SERIES_UID=uid), record, relative,
                                               nifti_hash, json_hash)
            (dataset / path).parent.mkdir(parents=True, exist_ok=True)
            (dataset / path).write_bytes(data)
        sources[iid] = dict(SOURCE_PTID=row['PTID'], STUDY_DATE=row['MRI_STUDY_DATE'], MODALITY=row['MODALITY'],
                            SOURCE_IMAGE_ID=iid, SERIES_UID=uid, NIFTI_SHA256=nifti_hash,
                            ORIGINAL_NIFTI=str(relative), ORIGINAL_JSON_SHA256=json_hash,
                            DICOM_MANIFEST_SHA256=record['DICOM_MANIFEST_SHA256'] if record else '')
        events.emit('check', 'Check original images', completed=number, total=len(rows))
    return files, sources, sidecars, step2


def write_bids_metadata(dataset, scans):
    for (sub, ses), files in scans.items():
        write(dataset / sub / ses / f'{sub}_{ses}_scans.tsv', files)
    conversion.save(dataset / 'dataset_description.json', dict(Name='ADNI resting-state study', BIDSVersion='1.10.0',
         DatasetType='raw', GeneratedBy=[{'Name': conversion.GENERATOR}]))
    (dataset / 'README').write_text(
        'Each session contains resting BOLD and T1w scans identified by their ADNI Image IDs. '
        'See sourcedata/sub-<id>.json for the session mapping and acquisition dates.\n')


def copy_verified(source, target, digest, events):
    """Write an independent copy and check it against the original acquisition."""
    events.checkpoint()
    shutil.copyfile(source, target)
    events.checkpoint()
    if sha(target) != digest:
        raise ValueError(f'Copy differs from the original file: {source}')


def prepare_layout(original, dataset, pairs, sources, sidecars, step2, batch_id, events):
    """Build each session from the verified Step 2 images and metadata."""
    scans = defaultdict(list)
    records, audits = [], []
    for number, (epi, t1) in enumerate(pairs, 1):
        sub = 'sub-' + epi['PTID'].replace('_', '')
        ses = conversion.pair_session_id(epi['IMAGE_ID'], t1['IMAGE_ID'])
        pair = dict(bids_subject_id=sub, bids_session_id=ses)
        for row, counterpart in ((epi, t1), (t1, epi)):
            stem = conversion.pair_stem(pair, row['MODALITY'])
            (dataset / stem.parent).mkdir(parents=True)
            iid = row['IMAGE_ID']
            source = original / original_stem(row)
            image = stem.with_suffix('.nii.gz')
            published = stem.with_suffix('.json')
            copy_verified(source.with_suffix('.nii.gz'), dataset / image, sources[iid]['NIFTI_SHA256'], events)
            meta = paired_metadata(sidecars[iid], row, counterpart['IMAGE_ID'])
            conversion.save(dataset / published, meta)
            scans[sub, ses].append(dict(filename=str(image.relative_to(Path(sub, ses)))))
            records.append(dict(sources[iid], BIDS_NIFTI=str(image),
                                CONVERTED_JSON_SHA256=sha(dataset / published)))
            audits.append(dict({key: row[key] for key in AUDIT_FIELDS[:5]}, status='converted', reason='',
                               bids_nifti=str(image), bids_session_id=ses))
        events.emit('copy', 'Copy BIDS sessions', completed=number, total=len(pairs), images=len(records))
    write_bids_metadata(dataset, scans)
    participant_hashes = {}
    for sub, data in participant_records(records, batch_id).items():
        path = dataset / 'sourcedata' / f'{sub}.json'
        conversion.save(path, data)
        participant_hashes[sub] = sha(path)
    directory = dataset / EVIDENCE
    directory.mkdir(parents=True, exist_ok=True)
    conversion.write_evidence(directory, records, audits,
                              [*conversion.HASH_FIELDS, 'ORIGINAL_NIFTI', 'ORIGINAL_JSON_SHA256'],
                              [*AUDIT_FIELDS, 'bids_session_id'], None, None,
                              source_layout='Copied', session_scheme='image_ids', original=str(original),
                              step2=step2, sidecar_fields_version=2, batch_id=batch_id,
                              participant_hashes=participant_hashes)


def publish_layout(study, dataset, destination, files, *, empty_folder, events):
    """Publish only a complete dataset. Never move or remove the input files."""
    for source, expected in files.items():
        events.checkpoint()
        if source.resolve() != source or fingerprint(source) != expected:
            raise ValueError(f'Input changed during BIDS conversion: {source}')
    generated = layout_files(dataset)
    receipt = destination / EVIDENCE / 'conversion.json'
    try:
        if destination.is_symlink() or (destination.exists() and (not empty_folder or any(destination.iterdir()))):
            raise ValueError('BIDS destination already exists')
        events.checkpoint()
        events.emit('publish', 'Publish BIDS dataset')
        dataset.rename(destination)
        save_handoff(study, 'convert', destination, receipt)
    except BaseException:
        if not dataset.exists():
            # An interruption after the atomic handoff can leave a complete published study.
            if read_handoff(study, pinned=str(receipt)) is not None:
                raise
            if layout_files(destination) != generated:
                raise RuntimeError(f'BIDS output changed during publication. Preserve {destination}')
            destination.rename(dataset)
            if empty_folder:
                destination.mkdir(mode=0o700)
        raise
    handoff = read_handoff(study)
    if handoff is None or handoff.root != destination or handoff.receipt != receipt:
        raise ValueError('Published dataset does not match the active study record')
    events.emit('verified', 'Verified study record')


def layout_files(root):
    return {p.relative_to(root): fingerprint(p) for p in root.rglob('*') if p.is_file() or p.is_symlink()}


def copy_to_bids(study, original, destination, *, batch_id=None, events=None):
    if events is None:
        events = ExecutionEvents()
    if batch_id is None:
        batch_id = study.name
    events.emit('start', 'Build BIDS', study=str(study), original=str(original),
                destination=str(destination), batch_id=batch_id)
    events.checkpoint()
    if not original.is_dir() or original.resolve() != original or original.is_relative_to(REPO):
        raise ValueError(f'Missing or redirected participant folder: {original}')
    if destination.resolve() != destination or destination.is_symlink():
        raise ValueError('Use a new BIDS destination without symbolic links')
    rows = discover_rows(original, events)
    pairs = list(filename_pairs(rows))
    epi = sum(row['MODALITY'] == 'EPI' for row in rows)
    events.emit('discovery', 'Found original images', participants=len({row['PTID'] for row in rows}),
                sessions=len(pairs), epi=epi, t1=len(rows) - epi, images=0, completed=0, total=len(rows))
    empty_folder = destination.parent == study and destination.name != 'bids' and destination.is_dir()
    new_output(destination, {original / row['PTID'] for row in rows} if original == study else [original],
               allow_empty=empty_folder)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix='.adni-bids-') as tmp:
        dataset = Path(tmp) / 'dataset'
        dataset.mkdir(mode=0o700)
        files, sources, sidecars, step2 = source_files(original, rows, dataset, events)
        prepare_layout(original, dataset, pairs, sources, sidecars, step2, batch_id, events)
        publish_layout(study, dataset, destination, files, empty_folder=empty_folder, events=events)
    return len(rows), destination / 'sourcedata'
