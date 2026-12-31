"""Participant-level acquisition records shared by BIDS, preparation and batch merging."""
from hashlib import sha256
import json
import re
from pathlib import Path

from support.pipeline._shared import read, read_json, sha
from support.pipeline._scan_contract import (PARTICIPANT, bids_metadata, image_id, original_stem,
                                             pair_session_id, pair_stem, scan_date)

ROLES = {'FMRI': 'EPI', 'T1': 'T1'}
HASHES = ('NiftiSHA256', 'OriginalJSONSHA256', 'BIDSJSONSHA256')
SOURCE_FIELDS = ('Step2Root', 'SelectionReceipt', 'SelectionSHA256')
MAPPING_IGNORE = 'sub-*/sub-*_mapping.json\n'
SUBJECT = 'subject.json'
RECORD_TASKS = {
    'Step01': 'selection',
    'Step02': 'conversion',
    'Step04A': 'preparation',
    'Step04B': 'preprocessing',
    'Step05': 'postprocessing',
    'Step06': 'merge',
    'Step07': 'quality_control',
    'Step08': 'export',
    'Step09': 'harmonization',
}
MAPPING_FIELDS = ('SubjectID', 'BIDSSubjectID', 'Sessions')
STEP3_FIELDS = ('mapping_version', 'selection', 'dataset_description', 'record_sha256')


def compatible_binding_readers(proof, current):
    """Allow only the reviewed Step 2 filename change for pre-rename Step 4A receipts."""
    # The earlier readers checked the same scan identities and file hashes.
    # Both reader pairs are pinned so subsequent changes still require review.
    previous = ('cd849768c8d849cefa30cac91b45f69910e503e61ce5375143d6fa95adb5e478',
                'dcae86a5bb00746ae72181878fa566cb91640d54e263642022f01cb860d456ca')
    renamed = ('32649f5456787ac1a6f2dcae14adb1c6f55b90af8f92de2325c20018ed01ec47',
               '90805cd3b8a676b11195bc7ab2c35c6f015ed42650187802b49c7e1bf96476a2')
    keys = ('code', 'scan_contract_code')
    return (tuple(proof[k]['sha256'] for k in keys) == previous
            and tuple(current[k]['sha256'] for k in keys) == renamed
            and proof['scanner_code']['sha256'] == current['scanner_code']['sha256'])


def subject_filename(ptid, step, action=None):
    """Name the record by participant and task, including the two distinct Step 9 runs."""
    if not PARTICIPANT.fullmatch(ptid):
        raise ValueError(f'Invalid participant ID: {ptid}')
    task = RECORD_TASKS[step]
    if step == 'Step09':
        if action not in ('audit', 'fit'):
            raise ValueError('Step 9 requires an audit or fit action.')
        task = f'{task}_{action}'
    return f'{ptid}_{task}.json'


def subject_path(folder, step, action=None):
    """Keep the original name on resume and reject ambiguous or redirected records."""
    legacy = folder / SUBJECT
    if step == 'Step03':
        return legacy
    current = folder / subject_filename(folder.name, step, action)
    if legacy.is_symlink() or current.is_symlink():
        raise ValueError(f'Redirected participant record in {folder}.')
    if legacy.exists():
        if current.exists():
            raise ValueError(f'Conflicting participant records in {folder}.')
        return legacy
    return current


def write_subject(folder, step, subject, **data):
    """Store a checksummed record beside the participant's files."""
    from support.start._study import settings
    if not PARTICIPANT.fullmatch(subject) or folder.resolve() != folder:
        raise ValueError('Invalid or redirected participant output folder.')
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = subject_path(folder, step)
    if path.is_symlink():
        raise ValueError(f'Redirected participant record: {path}')
    value = dict(version=1, subject=subject, step=step, **data)
    settings(path, dict(value, record_sha256=selection_digest(value)))


def read_subject(folder, step, subject, *, action=None):
    path = subject_path(folder, step, action)
    if path.resolve() != path:
        raise ValueError(f'Redirected participant record: {path}')
    data = read_json(path)
    digest = data.pop('record_sha256', None)
    if (data.get('version') != 1 or data.get('step') != step or data.get('subject') != subject
            or digest != selection_digest(data)):
        raise ValueError(f'Participant record changed: {path}')
    return data


def selection_for_subject(data, ptid):
    """Keep only the participant's own selected scans, source QC and repair evidence."""
    if not data:
        return None
    images = [row for row in data['images'] if row['PTID'] == ptid]
    if not images:
        return None
    ids = {r['IMAGE_ID'] for r in images if r['MODALITY'] == 'EPI'}
    timing = {iid: data['timing'][iid] for iid in ids if iid in data['timing']}
    paths = {path for item in timing.values() for path, *_ in item['matches']}
    return dict(selection_sha256=data['selection_sha256'], images=images,
                pairs=[r for r in data['pairs'] if r['subject_id'] == ptid],
                epi=[r for r in data['epi'] if r['PTID'] == ptid],
                ages=[r for r in data['ages'] if r['PTID'] == ptid],
                quality=[r for r in data['quality'] if r['IMAGE_ID'] in ids],
                phase={role: {iid: rows[iid] for iid in ids if iid in rows}
                       for role, rows in data['phase'].items()},
                phase_sources=data['phase_sources'], timing=timing,
                timing_sources={path: data['timing_sources'][path] for path in paths})


def publish_selection(folder, receipt, proof):
    """Keep held decisions alongside accepted pairs, even for a participant with no downloads."""
    images = read(proof['outputs']['candidates']['path'])
    decisions = read(proof['outputs']['epi']['path'])
    pairs = read(proof['outputs']['mapping']['path'])
    selected = selection_records(receipt) if pairs else None
    for ptid in {row['PTID'] for row in images}:
        write_subject(folder / ptid, 'Step01', ptid, selection_sha256=sha(receipt),
                      images=[r for r in images if r['PTID'] == ptid],
                      decisions=[r for r in decisions if r['PTID'] == ptid],
                      pairs=[r for r in pairs if r['subject_id'] == ptid],
                      policy=read_json(proof['outputs']['policy']['path']),
                      selection=selection_for_subject(selected, ptid))


def selection_from_stage(receipt, ptid, selection_hash):
    """Use the participant's selection when a current Step 1 record is available."""
    path = Path(receipt).parent / ptid
    if not subject_path(path, 'Step01').exists():
        return None
    entry = read_subject(path, 'Step01', ptid)
    if entry['selection_sha256'] != selection_hash:
        raise ValueError(f'Step 1 selection identity changed for {ptid}.')
    return entry['selection']


def session_mapping(mapping, sessions):
    """Return just the selected sessions, without copying evidence for other visits."""
    return dict(SubjectID=mapping['SubjectID'], BIDSSubjectID=mapping['BIDSSubjectID'], Sessions=sessions)


def step3_mapping(mapping, selection, description):
    """Seal the mapping once. Sessions already contain the image and sidecar digests."""
    data = session_mapping(mapping, mapping['Sessions'])
    data.update(mapping_version=2, selection=selection, dataset_description=description)
    data['record_sha256'] = selection_digest(data)
    validate_participant(data)
    return data


def step3_record_path(path, mapping):
    """Locate the evidence in a validated mapping or beside a legacy mapping."""
    legacy = path.parent / SUBJECT
    if legacy.exists() or legacy.is_symlink():
        if 'mapping_version' in mapping:
            raise ValueError(f'Conflicting Step 3 participant records: {path}')
        return legacy
    return path if 'mapping_version' in mapping else None


def step3_subject(path, mapping):
    """Read verified selection evidence without requiring the original study."""
    record = step3_record_path(path, mapping)
    if record == path:
        return mapping['selection']
    if record is None:
        return None
    return step3_selection(read_subject(path.parent, 'Step03', mapping['SubjectID']), mapping, sha(path))


def step3_inventory(mapping, fingerprint):
    """List each participant file with the digest pinned by the validated mapping."""
    files = {mapping_path(mapping['BIDSSubjectID']).name: fingerprint}
    for session in mapping['Sessions']:
        for role in ROLES:
            scan = session[role]
            stem = str(Path(scan['BIDSStem']).relative_to(mapping['BIDSSubjectID']))
            files[stem + '.nii.gz'] = scan['NiftiSHA256']
            files[stem + '.json'] = scan['BIDSJSONSHA256']
    return files


def step3_selection(record, mapping, fingerprint):
    """Check either the local or archived Step 3 snapshot without a dataset root."""
    ptid = mapping['SubjectID']
    if record['mapping_sha256'] != fingerprint or record['sessions'] != mapping['Sessions']:
        raise ValueError(f'Step 3 participant mapping changed for {ptid}.')
    if record['files_sha256'] != step3_inventory(mapping, fingerprint):
        raise ValueError(f'Step 3 participant file inventory differs from the mapping for {ptid}.')
    return checked_selection(record, mapping)


def checked_selection(record, mapping):
    ptid = mapping['SubjectID']
    if 'dataset_description' in record:
        description = record['dataset_description']
        if (not isinstance(description, dict) or not description.get('Name') or not description.get('BIDSVersion')
                or description.get('DatasetType') != 'raw' or not description.get('GeneratedBy')):
            raise ValueError(f'Invalid Step 3 dataset description for {ptid}.')
    selected = record['selection']
    if selected is not None and (not isinstance(selected, dict) or not selected):
        raise ValueError(f'Invalid Step 3 selection for {ptid}.')
    if selected and selected.get('version') == 2:
        # A union of visits can have a different selection source for every EPI.
        sources = selected['sources']
        if (selected['selection_sha256'] != selection_digest(sources)
                or set(sources) != {s['FMRI']['ImageID'] for s in mapping['Sessions']}):
            raise ValueError(f'Invalid merged selection for {ptid}.')
        for session in mapping['Sessions']:
            source = sources[session['FMRI']['ImageID']]
            expected = session.get('Source', {}).get('SelectionSHA256')
            if source['batch'] != session['BatchID'] or (expected and source['selection_sha256'] != expected):
                raise ValueError(f'Merged selection differs from the mapping for {ptid}.')
    if selected and (
            any(row['PTID'] != ptid for key in ('images', 'epi', 'quality', 'ages') for row in selected[key])
            or any(row['subject_id'] != ptid for row in selected['pairs'])
            or (selected.get('version', 1) == 1 and any(
                s['Source']['SelectionSHA256'] != selected['selection_sha256'] for s in mapping['Sessions']))):
        raise ValueError(f'Selection evidence does not belong to {ptid}.')
    return selected


def subject_evidence(dataset):
    """Reconstruct the Step 1 inputs from this dataset's participant records alone."""
    paths = mapping_files(dataset)
    records = []
    for path in paths:
        records.append(step3_subject(path, read_participant(path)))
    if not any(records):
        return None  # Standalone imports carry no selection.
    if not all(records):
        raise ValueError('Incomplete Step 3 participant selection evidence.')
    if any(record.get('version') == 2 for record in records):
        from support.workflow._archive_inputs import merged_inputs
        inputs = [(dict(record, version=record.get('version', 1)), read_participant(path)['Sessions'])
                  for path, record in zip(paths, records)]
        return merged_inputs(inputs, {p.parent.name: sha(p) for p in paths})
    same = ('selection_sha256', 'phase_sources')
    if any(record[k] != records[0][k] for record in records for k in same):
        raise ValueError('Conflicting participant selection sources.')
    data = {key: records[0][key] for key in same}
    data['version'] = 1
    data['mappings'] = {p.parent.name: sha(p) for p in paths}
    for key in ('images', 'epi', 'quality', 'ages', 'pairs'):
        data[key] = [row for record in records for row in record[key]]
    data['timing'] = {iid: row for record in records for iid, row in record['timing'].items()}
    data['timing_sources'] = {path: digest for record in records for path, digest in record['timing_sources'].items()}
    data['phase'] = {}
    for record in records:
        for role, rows in record['phase'].items():
            data['phase'].setdefault(role, {}).update(rows)
    return data


def mapping_path(sub):
    return Path(sub) / f'{sub}_mapping.json'


def mapping_files(dataset):
    """Locate participant records, keeping earlier BIDS datasets readable."""
    dataset = Path(dataset)
    current = sorted(dataset.glob('sub-*/sub-*_mapping.json'))
    previous = sorted((dataset / 'sourcedata').glob('sub-*.json'))
    if current and previous:
        raise ValueError('Multiple participant mapping layouts in the same dataset.')
    return current or previous


def is_mapping(path):
    parts = Path(path).parts
    if len(parts) < 2:
        return False
    folder, name = parts[-2:]
    return ((folder == 'sourcedata' and name.startswith('sub-') and name.endswith('.json'))
            or (folder.startswith('sub-') and name == f'{folder}_mapping.json'))


def session_identity(session):
    """Compare visits across batches while retaining selection and scan hashes."""
    identity = {key: value for key, value in session.items() if key != 'BatchID'}
    if 'Source' in session:
        identity['Source'] = {'SelectionSHA256': session['Source']['SelectionSHA256']}
    return identity


def paired_metadata(raw, row, matched_id):
    """Add the counterpart for this session to a fresh copy of the converter fields."""
    meta = bids_metadata(raw, row)
    key = 'MatchedT1ImageID' if row['MODALITY'] == 'EPI' else 'MatchedFMRIImageID'
    other = 'MatchedFMRIImageID' if key == 'MatchedT1ImageID' else 'MatchedT1ImageID'
    if other in meta or (key in meta and image_id(meta[key]) != matched_id):
        raise ValueError(f"Conflicting matched Image ID for I{row['IMAGE_ID']}")
    meta[key] = matched_id
    return meta


def _fields(data, names):
    if not isinstance(data, dict) or set(data) != set(names):
        raise ValueError('Invalid participant metadata fields.')


def validate_participant(data):
    """Check canonical IDs, relative stems and source identity across a participant's sessions."""
    current = isinstance(data, dict) and 'mapping_version' in data
    _fields(data, MAPPING_FIELDS + STEP3_FIELDS if current else MAPPING_FIELDS)
    if current:
        payload = {k: v for k, v in data.items() if k != 'record_sha256'}
        if data['mapping_version'] != 2 or data['record_sha256'] != selection_digest(payload):
            raise ValueError('Participant record changed or unsupported Step 3 mapping version.')
    ptid, sub, sessions = data['SubjectID'], data['BIDSSubjectID'], data['Sessions']
    if (not isinstance(ptid, str) or not PARTICIPANT.fullmatch(ptid)
            or sub != 'sub-' + ptid.replace('_', '') or not isinstance(sessions, list) or not sessions):
        raise ValueError('Invalid participant or empty session list.')
    acquisitions = {}
    bids_hashes = set()
    for session in sessions:
        fields = ('SessionID', 'BatchID', 'FMRI', 'T1')
        has_source = 'Source' in session
        _fields(session, (*fields, 'Source') if has_source else fields)
        if has_source:
            source = session['Source']
            _fields(source, SOURCE_FIELDS)
            root = source['Step2Root']
            if (not isinstance(root, str) or not root or '..' in Path(root).parts
                    or (not Path(root).is_absolute() and len(Path(root).parts) > 1)):
                raise ValueError('Invalid Step 2 source folder.')
            receipt, digest = source['SelectionReceipt'], source['SelectionSHA256']
            if (receipt, digest) != (None, None) and (
                    not isinstance(receipt, str) or not Path(receipt).is_absolute()
                    or not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest)):
                raise ValueError('Invalid Step 2 selection record.')
        batch = session['BatchID']
        if (not isinstance(batch, str) or not batch.strip() or batch in ('.', '..')
                or re.search(r'[/\\\x00-\x1f]', batch)):
            raise ValueError('Invalid BatchID. Use a single batch name.')
        for role in ROLES:
            fields = ('ImageID', 'StudyDate', 'OriginalStem', 'BIDSStem', *HASHES)
            if has_source:
                fields += ('DICOMManifestSHA256',)
                if 'SeriesInstanceUID' in session[role]:
                    fields += ('SeriesInstanceUID',)  # Older mappings included the series UID.
            _fields(session[role], fields)
        ses = session['SessionID']
        if ses != pair_session_id(session['FMRI']['ImageID'], session['T1']['ImageID']):
            raise ValueError('SessionID disagrees with the two Image IDs.')
        pair = dict(bids_subject_id=sub, bids_session_id=ses)
        for role, modality in ROLES.items():
            scan = session[role]
            iid, day = scan['ImageID'], scan['StudyDate']
            if iid != image_id(iid) or day != scan_date(day):
                raise ValueError('Invalid ImageID or StudyDate.')
            row = dict(PTID=ptid, MODALITY=modality, IMAGE_ID=iid, MRI_STUDY_DATE=day)
            if (scan['OriginalStem'] != str(original_stem(row))
                    or scan['BIDSStem'] != str(pair_stem(pair, modality))):
                raise ValueError('Participant scan path disagrees with its identity.')
            if any(not isinstance(scan[key], str) or not re.fullmatch('[0-9a-f]{64}', scan[key])
                   for key in HASHES):
                raise ValueError('Invalid participant scan SHA-256.')
            if has_source:
                uid, digest = scan.get('SeriesInstanceUID'), scan['DICOMManifestSHA256']
                if (uid is not None and not isinstance(uid, str) or not isinstance(digest, str)
                        or (digest and (uid == '' or not re.fullmatch(r'[0-9a-f]{64}', digest)))):
                    raise ValueError('Invalid DICOM series evidence.')
            identity = (modality, day, scan['NiftiSHA256'], scan['OriginalJSONSHA256'])
            if iid in acquisitions and (role == 'FMRI' or acquisitions[iid] != identity):
                raise ValueError(f'Duplicate or conflicting acquisition I{iid}.')
            acquisitions[iid] = identity
            if scan['BIDSJSONSHA256'] in bids_hashes:
                raise ValueError('Duplicate BIDS JSON hash across paired scans.')
            bids_hashes.add(scan['BIDSJSONSHA256'])
    if current:
        checked_selection(data, data)


def participant_records(evidence, batch_id, *, source=None):
    """Group conversion evidence by participant and session, retaining each session's hashes."""
    participants, sessions = {}, {}
    for row in evidence:
        sub, ses = Path(row['BIDS_NIFTI']).parts[:2]
        data = participants.setdefault(sub, dict(SubjectID=row['SOURCE_PTID'], BIDSSubjectID=sub, Sessions=[]))
        if data['SubjectID'] != row['SOURCE_PTID']:
            raise ValueError('Conflicting participant in conversion evidence.')
        if (sub, ses) not in sessions:
            sessions[sub, ses] = dict(SessionID=ses, BatchID=batch_id)
            if source is not None:
                sessions[sub, ses]['Source'] = source
            data['Sessions'].append(sessions[sub, ses])
        session = sessions[sub, ses]
        role = 'FMRI' if row['MODALITY'] == 'EPI' else 'T1'
        if role in session:
            raise ValueError(f'Duplicate {role} in {ses}.')
        session[role] = dict(ImageID=row['SOURCE_IMAGE_ID'], StudyDate=row['STUDY_DATE'],
                             OriginalStem=row['ORIGINAL_NIFTI'].removesuffix('.nii.gz'),
                             BIDSStem=row['BIDS_NIFTI'].removesuffix('.nii.gz'),
                             NiftiSHA256=row['NIFTI_SHA256'], OriginalJSONSHA256=row['ORIGINAL_JSON_SHA256'],
                             BIDSJSONSHA256=row['CONVERTED_JSON_SHA256'])
        if source is not None:
            session[role]['DICOMManifestSHA256'] = row['DICOM_MANIFEST_SHA256']
    for data in participants.values():
        validate_participant(data)
    return participants


def read_participant(path):
    path = Path(path)
    if path.resolve() != path:
        raise ValueError(f'Redirected participant mapping: {path}')
    data = read_json(path)
    validate_participant(data)
    sub = data['BIDSSubjectID']
    step3_record_path(path, data)
    if path.parts[-2:] not in (mapping_path(sub).parts, ('sourcedata', f'{sub}.json')):
        raise ValueError(f'Participant mapping filename mismatch: {path}')
    return data


def participant_rows(path):
    """Read one participant's sessions into the acquisition fields used by Step 4A."""
    path = Path(path)
    data = read_participant(path)
    for session in data['Sessions']:
        for role, modality in ROLES.items():
            scan = session[role]
            uid = scan.get('SeriesInstanceUID')
            if uid is None and 'Source' in session:
                sidecar = path.parent.parent / (scan['BIDSStem'] + '.json')
                uid = read_json(sidecar).get('SeriesInstanceUID')
            yield dict(SOURCE_PTID=data['SubjectID'], STUDY_DATE=scan['StudyDate'], MODALITY=modality,
                       SOURCE_IMAGE_ID=scan['ImageID'], SERIES_UID=uid or '',
                       NIFTI_SHA256=scan['NiftiSHA256'], ORIGINAL_NIFTI=scan['OriginalStem'] + '.nii.gz',
                       BIDS_NIFTI=scan['BIDSStem'] + '.nii.gz', ORIGINAL_JSON_SHA256=scan['OriginalJSONSHA256'],
                       CONVERTED_JSON_SHA256=scan['BIDSJSONSHA256'],
                       DICOM_MANIFEST_SHA256=scan.get('DICOMManifestSHA256', ''))


def participant_source(dataset):
    """Resolve one conversion's input from its participant files. Never guess between sources."""
    dataset = Path(dataset)
    paths = mapping_files(dataset)
    if not paths:
        return {}
    selected = None
    for path in paths:
        data = read_participant(path)
        for session in data['Sessions']:
            if 'Source' not in session:
                raise ValueError(f'Missing Step 2 source for {path.stem}.')
            source = session['Source']
            original = dataset.parent / source['Step2Root']
            if original.resolve() != original:
                raise ValueError(f'Redirected Step 2 source: {original}')
            current = dict(original=str(original), selection=source['SelectionReceipt'],
                           selection_sha256=source['SelectionSHA256'])
            if selected is not None and selected != current:
                raise ValueError('Participant records refer to different Step 2 inputs.')
            selected = current
    return selected


VERIFICATION = 'adni_verification.json'


def selection_records(receipt):
    """Keep the selected acquisitions and verified QC evidence needed after conversion."""
    from support.pipeline._shared import proof_files, read, sha, unchanged, verify_bundle
    from support.pipeline._scan_contract import VERSION, selected_rows, pair_mapping
    from support.pipeline._phase_evidence import selected_source_rows, source_tables
    from support.pipeline._qc_tables import timing_sources, timing_index
    from support.pipeline._scan_age import selected_ages

    digest = sha(receipt)
    proof = proof_files(receipt)
    if proof.get('kind') != VERSION or 'epi' not in proof['outputs']:
        return None
    images = selected_rows(proof)
    pairs = pair_mapping(proof, images)
    epis = read(proof['outputs']['epi']['path'])
    ids = {r['IMAGE_ID'] for r in images if r['MODALITY'] == 'EPI'}
    registry = proof['inputs'].get('source_qc_receipt')
    if not registry:
        return None
    folder = Path(registry['path']).parent
    artifact = verify_bundle(folder, 'source_qc_v1')
    if 'image_qc.tsv' not in artifact['outputs_sha256']:
        raise ValueError('Missing verified image QC table.')
    quality = [r for r in read(folder / 'image_qc.tsv') if r['IMAGE_ID'] in ids]
    ages = selected_ages(receipt, proof)
    phase = {}
    tables = source_tables(proof)
    paths, mriqc, audit, hashes = timing_sources(proof, None)
    hashes.update(paths)
    phase_hashes = {t['path']: t['sha256'] for t in tables.values()}
    if tables and all(Path(t['path']).is_file() for t in tables.values()):
        for role, field in [('GO2_QC', 'loni_image'), ('MRIQC', 'image_id')]:
            phase[role] = selected_source_rows(tables[role]['path'], field, ids)
    timing = {}
    if paths and all(Path(path).is_file() for path in hashes):
        records = [dict(MODALITY='EPI', SERIES_UID=r['SERIES_UID'], SOURCE_IMAGE_ID=r['IMAGE_ID'])
                   for r in images if r['MODALITY'] == 'EPI']
        spine, candidates, holds, rows = timing_index(paths, mriqc, audit, records)
        for iid in sorted(ids):
            matches = [[path, number, method, rows[path, number]]
                       for (path, number), method in candidates[iid].items()]
            timing[iid] = dict(spine=spine.get(iid), held=bool(holds.get(iid)), matches=matches)
    hashes.update(phase_hashes)
    unchanged({path: value for path, value in hashes.items() if Path(path).is_file()})
    proof_files(receipt)
    unchanged({receipt: digest})
    return dict(selection_sha256=digest, images=images, pairs=pairs, epi=epis, ages=ages, quality=quality,
                phase=phase, phase_sources=tables, timing=timing, timing_sources=paths)


def selection_digest(sources):
    """Identify the combined selection without assigning one batch's receipt to another."""
    return sha256(json.dumps(sources, sort_keys=True, allow_nan=False).encode()).hexdigest()


def verification_record(dataset):
    """Resolve only files inside the current dataset, even if the study has moved."""
    description = dataset / 'dataset_description.json'
    record = dataset / VERIFICATION
    if description.resolve() != description or record.resolve() != record:
        raise ValueError('Redirected Step 3 verification record.')
    digest = read_json(description).get('ADNIVerificationSHA256')
    if not record.is_file() or not digest:
        raise ValueError('Missing Step 3 verification records. Rebuild BIDS with verified pair and QC records.')
    data = read_json(record)
    if sha(record) != digest or data.get('version') not in (1, 2):
        raise ValueError('Step 3 verification record changed or unsupported.')
    paths = mapping_files(dataset)
    if any(p.resolve() != p for p in paths):
        raise ValueError('Redirected Step 3 participant mapping.')
    actual = {p.parent.name: sha(p) for p in paths}
    if not actual or actual != data['mappings']:
        raise ValueError('Step 3 participant mapping changed or missing.')
    if data['version'] == 2:
        sources = data['sources']
        expected = {}
        for path in paths:
            for session in read_participant(path)['Sessions']:
                iid = session['FMRI']['ImageID']
                source = sources[iid]
                selection = session.get('Source', {}).get('SelectionSHA256')
                if (iid in expected or source['batch'] != session['BatchID']
                        or (selection and source['selection_sha256'] != selection)):
                    raise ValueError(f'Archived selection differs from the mapping for I{iid}.')
                expected[iid] = source
        if expected != sources or data['selection_sha256'] != selection_digest(sources):
            raise ValueError('Archived selection sources changed or are incomplete.')
    return data
