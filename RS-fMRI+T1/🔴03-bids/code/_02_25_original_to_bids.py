"""Build Image ID sessions and preserve the original NIfTI and JSON bytes."""
from collections import defaultdict
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import re
import shutil
import sys

from support.pipeline import _scan_contract as conversion
from support.pipeline._participant_metadata import (MAPPING_IGNORE, SUBJECT, mapping_path, paired_metadata,
                                                    participant_records, participant_rows, read_participant, read_subject,
                                                    selection_from_stage, write_subject)
from support.pipeline._shared import REPO, new_output, read_json, resident, sha
from support.start._error_log import failure_folder, new_error_sheet
from support.start._events import ExecutionEvents

MAX_PAIR_DAYS = 28
EVIDENCE = conversion.EVIDENCE
original_stem = conversion.original_stem
SUFFIXES = ('.nii.gz', '.json')


def has_participants(root):
    # A run with no successful scans can contain just the audit.
    if not root.is_dir() or root.is_symlink():
        return False
    if (root / conversion.STEP2_AUDIT).is_file() or (root / EVIDENCE / 'conversion-audit.tsv').is_file():
        return True
    return any(conversion.PARTICIPANT.fullmatch(path.name) and path.is_dir() for path in root.iterdir())


def discover_rows(original, events=None, *, excluded=()):
    """Index complete and incomplete pairs by the acquisition identity in the file names."""
    pattern = re.compile(r'(\d{3}_S_\d{4,})_(EPI|T1)_(\d{4}-\d{2}-\d{2})_I(0|[1-9]\d*)')
    by_id = {}
    for path in original.glob('*/*/*'):
        if events is not None:
            events.checkpoint()
        if path.parent.parent.name in excluded or path.parent.name not in ('EPI', 'T1') or path.name.startswith('.'):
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
    if not by_id and not excluded:
        raise ValueError(f'No NIfTI/JSON acquisitions found in {original}')
    return sorted(by_id.values(), key=lambda r: (r['PTID'], r['MRI_STUDY_DATE'], r['MODALITY'], int(r['IMAGE_ID'])))


def managed_records(original):
    """Legacy migration requires a complete conversion."""
    records, run = conversion.conversion_inventory(original)
    if run and run['failures']:
        raise ValueError('Step 2 has held or missing scans. Review the conversion audit.')
    return records, run


def validate_dicom_record(original, row, rec, relative, nifti_hash, json_hash, *, audit_only):
    iid = row['IMAGE_ID']
    identity = ('ORIGINAL_NIFTI', 'SOURCE_PTID', 'STUDY_DATE', 'MODALITY', 'SERIES_UID')
    expected = (str(relative), row['PTID'], row['MRI_STUDY_DATE'], row['MODALITY'], row['SERIES_UID'])
    if (tuple(rec[key] for key in identity) != expected or rec['NIFTI_SHA256'] != nifti_hash
            or rec['CONVERTED_JSON_SHA256'] != json_hash):
        raise ValueError(f'Original file or acquisition identity changed for I{iid}')
    if audit_only:
        return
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


def scan_identities(rows):
    fields = ('IMAGE_ID', 'PTID', 'MODALITY', 'MRI_STUDY_DATE', 'SERIES_UID')
    return sorted(tuple(row[key] for key in fields) for row in rows)


def stage2_selection(original, step2):
    """Use completed participants' own Step 2 records even when Step 1 is still on disk."""
    excluded = {r['PTID'] for r in step2['failures']}
    audits = defaultdict(list)
    for row in step2['audit_rows']:
        if row['PTID'] not in excluded:
            audits[row['PTID']].append(row)
    if not audits:
        raise ValueError('No fully converted participants. Review the Step 2 conversion audit.')
    available = {ptid for ptid in audits if (original / ptid / SUBJECT).exists()
                 or (original / ptid / SUBJECT).is_symlink()}
    if not available:
        return None  # Older, audit-only conversions.
    if available != audits.keys():
        raise ValueError('Incomplete Step 2 participant records.')
    images, pairs, snapshots = [], [], {}
    unpaired = False
    for ptid, rows in audits.items():
        record = read_subject(original / ptid, 'Step02', ptid)
        if (record['selection_sha256'] != step2['selection_sha256']
                or conversion.audit_digest(record['scans']) != conversion.audit_digest(rows)):
            raise ValueError(f'Step 2 participant record and audit disagree for {ptid}.')
        if record['files_sha256'] != conversion.step2_file_hashes(ptid, rows):
            raise ValueError(f'Step 2 participant file hashes disagree for {ptid}.')
        snapshot = record['selection']
        snapshots[ptid] = snapshot
        if snapshot is not None:
            chosen = snapshot['pairs']
            if (snapshot['selection_sha256'] != step2['selection_sha256']
                    or scan_identities(snapshot['images']) != scan_identities(rows)):
                raise ValueError(f'Mismatched Step 2 participant selection for {ptid}.')
        else:
            chosen = record.get('pairs')
            unpaired |= 'pairs' in record and chosen is None
        if chosen is not None:
            pairs.extend(chosen)
        images.extend(rows)
    if not pairs:
        # New records explicitly distinguish an unpaired import from a missing old mapping.
        return {} if unpaired else None
    conversion.validate_pairs(pairs, images)
    return dict(images=images, pairs=pairs, snapshots=snapshots, selection=step2['selection'],
                selection_sha256=step2['selection_sha256'])


def verified_selection(study, original, step2):
    from support.start._step_paths import selected_data

    if step2 and step2.get('audit_only'):
        selected = stage2_selection(original, step2)
        if selected is not None:
            return selected

    # Older conversions and standalone imports may have no recorded pairing in Step 2.
    records = original / EVIDENCE / 'pair-records.json'
    if step2 and (step2.get('pair_records_sha256') or records.exists() or records.is_symlink()):
        if records.resolve() != records or not records.is_file():
            raise ValueError('Missing or redirected Step 2 pair records.')
        content = records.read_bytes()
        if hashlib.sha256(content).hexdigest() != step2.get('pair_records_sha256'):
            raise ValueError('Step 2 pair records changed.')
        verified = json.loads(content)
    else:
        receipt = (Path(step2['selection']) if step2 and step2.get('selection') else
                   selected_data(study) / '07.run-manifest.json')
        if not receipt.is_file():
            return None
        try:
            digest = sha(receipt)
            proof = read_json(receipt)
        except json.JSONDecodeError:
            if step2:
                raise
            return None  # An unreadable selection cannot verify a standalone import.
        if step2 and step2.get('selection_sha256') and digest != step2['selection_sha256']:
            raise ValueError('Selection differs from the verified conversion.')
        if proof.get('kind') != conversion.SELECTION_VERSION or 'mapping' not in proof['outputs']:
            return None
        conversion.verify_selection_tables(proof)
        images = conversion.selected_rows(proof)
        verified = dict(images=images, pairs=conversion.pair_mapping(proof, images),
                        selection_sha256=digest, selection=str(receipt))
        if sha(receipt) != digest:
            raise ValueError('Selection changed during BIDS conversion.')
    if verified and step2 and verified['selection_sha256'] != step2['selection_sha256']:
        raise ValueError('Selection differs from the verified conversion.')
    return verified


def recorded_pairs(rows, verified):
    by_id = {row['IMAGE_ID']: row for row in rows}
    expected = {r['IMAGE_ID']: r for r in verified['images']}
    fields = ('PTID', 'MODALITY', 'MRI_STUDY_DATE')
    if by_id.keys() != expected.keys() or any(
            r[k] != expected[iid][k] for iid, r in by_id.items() for k in fields):
        raise ValueError('Files differ from the verified selection.')
    return [(by_id[conversion.image_id(pair['epi_image_id'])], by_id[conversion.image_id(pair['t1_image_id'])])
            for pair in verified['pairs']]


def filename_pairs(rows, *, max_pair_days=MAX_PAIR_DAYS, skipped=None, failed_epi=None):
    """Choose the unique closest T1w independently for each EPI in the same participant."""
    if max_pair_days < 0:
        raise ValueError('The maximum pairing interval must be nonnegative.')
    participants = defaultdict(list)
    for row in rows:
        participants[row['PTID']].append(row)
    for ptid, scans in participants.items():
        bold = [row for row in scans if row['MODALITY'] == 'EPI']
        anatomy = [(date.fromisoformat(row['MRI_STUDY_DATE']), row) for row in scans if row['MODALITY'] == 'T1']
        if not bold and skipped is not None:
            for _, t1 in anatomy:
                skipped.append(f"Skipped {ptid} T1w I{t1['IMAGE_ID']}: no EPI for this participant.")
        for epi in bold:
            day = date.fromisoformat(epi['MRI_STUDY_DATE'])
            offsets = [((acquired - day).days, t1) for acquired, t1 in anatomy]
            nearest = min((abs(delta) for delta, _ in offsets), default=None)
            candidates = [(delta, t1) for delta, t1 in offsets if abs(delta) == nearest]
            if nearest is not None and nearest <= max_pair_days and len(candidates) == 1:
                yield epi, candidates[0][1]
                continue
            ids = ', '.join('I' + t1['IMAGE_ID'] for _, t1 in candidates)
            if nearest is None:
                reason = 'No T1w available for this participant.'
            elif nearest > max_pair_days:
                reason = f'No T1w within {max_pair_days} days of the EPI.'
            else:
                unit = 'day' if nearest == 1 else 'days'
                reason = f'Tied nearest T1w scans at {nearest} {unit}: {ids}.'
            if skipped is not None:
                skipped.append(f"Skipped {ptid} EPI I{epi['IMAGE_ID']}: {reason}")
            if failed_epi is not None:
                dates = ', '.join(t1['MRI_STUDY_DATE'] for _, t1 in candidates)
                gaps = (candidates[0][0] if len(candidates) == 1 else
                        ', '.join(f'{delta:+d}' if delta else '0' for delta, _ in candidates))
                failed_epi.append((ptid, 'I' + epi['IMAGE_ID'], day.isoformat(), ids, dates, gaps, reason))


def write_pairing_failures(folder, rows):
    """Write one row per unmatched EPI, keeping tied candidate details in the same order."""
    from openpyxl.styles import Alignment

    folder.mkdir(mode=0o700)
    sheet = new_error_sheet(('Subject ID', 'EPI Image ID', 'EPI Date', 'Candidate T1 ID',
                             'T1 Date', 'Δ Days', 'Error Message'), (18, 17, 15, 28, 29, 16, 55))
    wrapped = Alignment(wrap_text=True, vertical='top')
    for index, row in enumerate(rows, 2):
        sheet.append(row)
        for column in range(4, 8):
            sheet.cell(index, column).alignment = wrapped
        sheet.cell(index, 6).number_format = '+0;-0;0'
    sheet.auto_filter.ref = sheet.dimensions
    sheet.parent.save(folder / 'failed_scans.xlsx')


def fingerprint(path):
    info = path.stat()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def source_files(original, rows, events, managed, step2):
    """Check all file pairs and carry forward any Step 2 provenance by Image ID."""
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
            validate_dicom_record(original, dict(row, SERIES_UID=uid), record, relative, nifti_hash, json_hash,
                                  audit_only=step2['audit_only'])
        sources[iid] = dict(SOURCE_PTID=row['PTID'], STUDY_DATE=row['MRI_STUDY_DATE'], MODALITY=row['MODALITY'],
                            SOURCE_IMAGE_ID=iid, SERIES_UID=uid, NIFTI_SHA256=nifti_hash,
                            ORIGINAL_NIFTI=str(relative), ORIGINAL_JSON_SHA256=json_hash,
                            DICOM_MANIFEST_SHA256=record['DICOM_MANIFEST_SHA256'] if record else '')
        events.emit('check', 'Check original images', completed=number, total=len(rows))
    return files, sources, sidecars


def dataset_description():
    return dict(Name='ADNI resting-state study', BIDSVersion='1.10.0',
                DatasetType='raw', GeneratedBy=[{'Name': conversion.GENERATOR}])


def write_bids_metadata(dataset):
    conversion.save(dataset / 'dataset_description.json', dataset_description())
    (dataset / '.bidsignore').write_text(MAPPING_IGNORE + 'sub-*/subject.json\n')


def session_metadata(sidecars, row, partner, source):
    meta = paired_metadata(sidecars[row['IMAGE_ID']], row, partner['IMAGE_ID'])
    if source['SERIES_UID']:
        meta['SeriesInstanceUID'] = source['SERIES_UID']
    return meta


def verify_layout(dataset, pairs, sources, sidecars, participants, events):
    """Read back the staged sessions and match each path to its original Step 2 scan."""
    expected = {}
    for epi, t1 in pairs:
        sub = 'sub-' + epi['PTID'].replace('_', '')
        session = conversion.pair_session_id(epi['IMAGE_ID'], t1['IMAGE_ID'])
        pair = dict(bids_subject_id=sub, bids_session_id=session)
        for scan, partner in ((epi, t1), (t1, epi)):
            path = conversion.pair_stem(pair, scan['MODALITY']).with_suffix('.nii.gz')
            if path in expected or scan['PTID'] != partner['PTID']:
                raise ValueError(f'Duplicate or mismatched BIDS session: {session}')
            expected[path] = scan, partner

    description = dataset_description()
    if read_json(dataset / 'dataset_description.json') != description:
        raise ValueError('Staged BIDS dataset description differs from the expected metadata.')
    inventory = {Path('dataset_description.json'), Path('.bidsignore')}
    for sub, data in participants.items():
        mapping = mapping_path(sub)
        inventory.update((mapping, mapping.parent / SUBJECT))
        path = dataset / mapping
        subject = read_subject(path.parent, 'Step03', data['SubjectID'])
        files = {path.name: sha(path)}
        if (read_participant(path) != data or subject['sessions'] != data['Sessions']
                or subject.get('dataset_description') != description
                or subject['mapping_sha256'] != files[path.name]):
            raise ValueError(f'Staged participant mapping differs for {sub}.')
        for record in participant_rows(path):
            events.checkpoint()
            image = Path(record['BIDS_NIFTI'])
            sidecar = image.with_suffix('').with_suffix('.json')
            inventory.update((image, sidecar))
            if image not in expected:
                raise ValueError(f'Unexpected or duplicated BIDS image: {image}')
            row, partner = expected.pop(image)
            source = sources[row['IMAGE_ID']]
            if (dataset / image).resolve() != dataset / image or (dataset / sidecar).resolve() != dataset / sidecar:
                raise ValueError(f'Redirected BIDS files: {image}')
            image_hash = sha(dataset / image)
            if image_hash != source['NIFTI_SHA256']:
                raise ValueError(f'Copy differs from the original file: {image}')
            raw = (dataset / sidecar).read_bytes()
            if json.loads(raw) != session_metadata(sidecars, row, partner, source):
                raise ValueError(f'BIDS JSON differs from the expected scan and partner: {sidecar}')
            digest = hashlib.sha256(raw).hexdigest()
            if record != dict(source, BIDS_NIFTI=str(image), CONVERTED_JSON_SHA256=digest):
                raise ValueError(f'BIDS mapping differs from the Step 2 scan: {image}')
            files[str(image.relative_to(sub))] = image_hash
            files[str(sidecar.relative_to(sub))] = digest
        if subject['files_sha256'] != files:
            raise ValueError(f'Staged file hashes differ for {sub}.')
    if expected or set(layout_files(dataset)) != inventory:
        raise ValueError('Staged BIDS files differ from the expected session inventory.')


def prepare_layout(original, dataset, pairs, sources, sidecars, step2, batch_id, events, verified):
    """Build each session from the verified Step 2 images and metadata."""
    records = []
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
            events.checkpoint()
            shutil.copyfile(source.with_suffix('.nii.gz'), dataset / image)
            events.checkpoint()
            conversion.save(dataset / published, session_metadata(sidecars, row, counterpart, sources[iid]))
            records.append(dict(sources[iid], BIDS_NIFTI=str(image),
                                CONVERTED_JSON_SHA256=sha(dataset / published)))
        events.emit('copy', 'Copy BIDS sessions', completed=number, total=len(pairs), images=len(records))
    write_bids_metadata(dataset)
    selection = step2 or verified or {}
    source = dict(Step2Root=str(original), SelectionReceipt=selection.get('selection'),
                  SelectionSHA256=selection.get('selection_sha256'))
    participants = participant_records(records, batch_id, source=source)
    for sub, data in participants.items():
        path = dataset / mapping_path(sub)
        conversion.save(path, data)
        ptid = data['SubjectID']
        prior = original / ptid
        evidence = None
        if verified and 'snapshots' in verified:
            evidence = verified['snapshots'][ptid]
        elif (prior / SUBJECT).exists() or (prior / SUBJECT).is_symlink():
            previous = read_subject(prior, 'Step02', ptid)
            if previous['selection_sha256'] != source['SelectionSHA256']:
                raise ValueError(f'Step 2 selection differs for {ptid}.')
            evidence = previous['selection']
        elif source['SelectionReceipt']:
            evidence = selection_from_stage(source['SelectionReceipt'], ptid, source['SelectionSHA256'])
        files = {path.name: sha(path)}
        for session in data['Sessions']:
            for role in ('FMRI', 'T1'):
                scan = session[role]
                stem = str(Path(scan['BIDSStem']).relative_to(sub))
                files[stem + '.nii.gz'] = scan['NiftiSHA256']
                files[stem + '.json'] = scan['BIDSJSONSHA256']
        write_subject(path.parent, 'Step03', ptid, sessions=data['Sessions'], selection=evidence,
                      files_sha256=files, mapping_sha256=sha(path), dataset_description=dataset_description())
    return participants


def publish_layout(dataset, destination, files, participants, *, empty_folder, events, report=None):
    """Publish only a complete dataset. Never move or remove the input files."""
    for source, expected in files.items():
        events.checkpoint()
        if source.resolve() != source or fingerprint(source) != expected:
            raise ValueError(f'Input changed during BIDS conversion: {source}')
    generated = layout_files(dataset)
    try:
        if destination.is_symlink() or (destination.exists() and (not empty_folder or any(destination.iterdir()))):
            raise ValueError('BIDS destination already exists')
        events.checkpoint()
        events.emit('publish', 'Publish BIDS dataset')
        dataset.rename(destination)
        for sub, expected in participants.items():
            path = destination / mapping_path(sub)
            if read_participant(path) != expected:
                raise ValueError(f'Published dataset does not match the participant mapping for {sub}.')
        if layout_files(destination) != generated:
            raise ValueError('Published dataset does not match the staged files.')
        if report:
            with conversion.publish_failure_report(*report):
                pass
    except BaseException:
        if not dataset.exists():
            if layout_files(destination) != generated:
                raise RuntimeError(f'BIDS output changed during publication. Preserve {destination}')
            destination.rename(dataset)
            if empty_folder:
                destination.mkdir(mode=0o700)
        raise


def layout_files(root):
    return {p.relative_to(root): fingerprint(p) for p in root.rglob('*') if p.is_file() or p.is_symlink()}


def copy_to_bids(study, original, destination, *, batch_id=None, events=None, max_pair_days=MAX_PAIR_DAYS):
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
    managed, step2 = conversion.conversion_inventory(original)
    verified = verified_selection(study, original, step2)
    failures = step2['failures'] if step2 else []
    selected = verified['images'] if verified else None
    if verified and 'snapshots' in verified:
        # Stage 2 alone can supply the completed participants. Its audit covers held scans.
        selected = None
    excluded = conversion.incomplete_participants(managed, failures, selected)
    rows = discover_rows(original, events, excluded=excluded)
    subjects = {row['PTID'] for row in rows}
    if excluded:
        managed = {iid: r for iid, r in managed.items() if r['SOURCE_PTID'] not in excluded}
        if verified:
            verified = dict(verified, images=[r for r in verified['images'] if r['PTID'] not in excluded],
                            pairs=[p for p in verified['pairs'] if p['subject_id'] not in excluded])
        if not rows and not managed:
            raise ValueError('No fully converted participants. Review the Step 2 conversion audit.')
    inputs = {original / subject for subject in subjects | excluded} if original == study else {original}
    empty_folder = destination.parent == study and destination.name != 'bids' and destination.is_dir()
    new_output(destination, inputs, allow_empty=empty_folder)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix='.adni-bids-') as tmp:
        skipped, failed_epi = [], []
        pairs = (recorded_pairs(rows, verified) if verified else
                 list(filename_pairs(rows, max_pair_days=max_pair_days, skipped=skipped, failed_epi=failed_epi)))
        acquisitions = {scan['IMAGE_ID'] for pair in pairs for scan in pair}
        events.emit('discovery', 'Found original images', participants=len({bold['PTID'] for bold, _ in pairs}),
                    sessions=len(pairs), epi=len(pairs), t1=len(acquisitions) - len(pairs),
                    images=0, completed=0, total=len(rows))
        dataset = Path(tmp) / 'dataset'
        dataset.mkdir(mode=0o700)
        files, sources, sidecars = source_files(original, rows, events, managed, step2)
        for message in skipped:
            events.emit('warning', message, count=1)
            if events.console is None:
                print(message, file=sys.stderr)
        report = None
        if failed_epi:
            target = failure_folder(destination)
            conversion.check_failure_folder(target, inputs)
            staged = Path(tmp) / 'report'
            write_pairing_failures(staged, failed_epi)
            report = staged, target
            workbook = target / 'failed_scans.xlsx'
        if not pairs:
            if report:
                events.checkpoint()
                with conversion.publish_failure_report(staged, target):
                    pass
                raise ValueError(f'No unambiguous EPI–T1w pairs. Review {workbook}')
            raise ValueError('No unambiguous EPI–T1w pairs. Check the acquisition dates and matching warnings.')
        participants = prepare_layout(original, dataset, pairs, sources, sidecars, step2, batch_id, events, verified)
        verify_layout(dataset, pairs, sources, sidecars, participants, events)
        publish_layout(dataset, destination, files, participants, empty_folder=empty_folder, events=events,
                       report=report)
        if report:
            message = f'Unmatched EPI scans: {len(failed_epi)}. See {workbook}'
            events.emit('report', message, workbook=str(workbook))
            if events.console is None:
                print(message, file=sys.stderr)
        if excluded:
            message = f'Excluded {len(excluded)} participant(s) with held or missing Step 2 scans.'
            events.emit('warning', message, count=len(excluded))
            if events.console is None:
                print(message, file=sys.stderr)
        events.emit('verified', 'Verified participant records')
    return len(acquisitions), destination
