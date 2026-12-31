"""Select Step 4B inputs from the published Step 3 files, without metadata repair."""
from hashlib import sha256
import json
from pathlib import Path

import nibabel as nib

from support.pipeline import _bound_plans as bound
from support.pipeline._participant_metadata import (SUBJECT, VERIFICATION, mapping_files, read_participant,
                                                    step3_subject, verification_record)
from support.pipeline._shared import omitted_description, read_json, resident_sha
from support.start._step_paths import public_output
from support.start._subject_outputs import participant


VERSION = 'step3-preprocessing-v1'
MANIFEST = 'step3-inputs.json'
IMAGE_DIR = 'images'


def recorded_value(value):
    """Keep invalid non-finite metadata out of strict JSON decision records."""
    try:
        json.dumps(value, allow_nan=False)
    except ValueError:
        return None
    return value


def _scan(root, participant, session, role):
    scan = session[role]
    stem = root / scan['BIDSStem']
    image, sidecar = stem.with_suffix('.nii.gz'), stem.with_suffix('.json')
    if image.resolve() != image or sidecar.resolve() != sidecar:
        raise ValueError(f'Redirected Step 3 scan: {stem}')
    if resident_sha(sidecar) != scan['BIDSJSONSHA256']:
        raise ValueError(f'Step 3 JSON differs from its participant mapping: {sidecar}')
    meta = read_json(sidecar)
    other = 'T1' if role == 'FMRI' else 'FMRI'
    identity = (participant['SubjectID'], scan['ImageID'], scan['StudyDate'], session[other]['ImageID'])
    if (meta.get('ADNISubjectID'), meta.get('ImageID'), meta.get('StudyDate'),
            meta.get(f'Matched{other}ImageID')) != identity:
        raise ValueError(f'Step 3 sidecar identity differs from the mapping: {sidecar}')
    if f'Matched{role}ImageID' in meta:
        raise ValueError(f'Unexpected self-reference in Step 3 sidecar: {sidecar}')
    if role == 'FMRI' and meta.get('TaskName') != 'rest':
        raise ValueError(f'Expected resting BOLD: {sidecar}')
    record = dict(PTID=participant['SubjectID'], IMAGE_ID=scan['ImageID'], MRI_STUDY_DATE=scan['StudyDate'],
                  SERIES_UID=meta.get('SeriesInstanceUID'), BIDS_ROOT=str(root), BIDS_NIFTI_PATH=str(image),
                  BIDS_JSON_PATH=str(sidecar), NIFTI_SHA256=scan['NiftiSHA256'], JSON_SHA256=scan['BIDSJSONSHA256'])
    return record, meta


def step3_inputs(dataset, keys, correction, timing='on'):
    """Use the exact sessions listed in Step 3, including separate copies of a shared T1w."""
    if correction not in ('on', 'off'):
        raise ValueError('Choose on or off for EPI correction.')
    # An older saved input list implicitly required timing. Preserve its image hashes on retry.
    if timing not in ('on', 'off', None):
        raise ValueError('Choose on or off for slice timing correction.')
    timing_setting = {} if timing is None else {'slice_timing_correction': timing}
    root = Path(dataset).expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f'Missing Step 3 input folder: {root}. Check --bids or PREVIOUS_STEP.')
    mappings = mapping_files(root)
    if not mappings:
        raise ValueError(f'Missing Step 3 participant mappings: {root}. '
                         'Expected sub-*/sub-*_mapping.json inside the input folder.')
    if keys is not None:
        subjects = {'sub-' + key.split(':', 1)[0].replace('_', '') for key in keys}
        mappings = [p for p in mappings if p.parent.name in subjects or p.stem in subjects]
    sources = {p.stem: p for p in mappings}
    description = root / 'dataset_description.json'
    descriptor = {}
    if description.exists() or description.is_symlink():
        if description.resolve() != description or not description.is_file():
            raise ValueError(f'Redirected or invalid Step 3 dataset description: {description}')
        descriptor = read_json(description)
        if not descriptor.get('Name') or not descriptor.get('BIDSVersion'):
            raise ValueError('Step 3 dataset_description.json requires Name and BIDSVersion.')
        sources['description'] = description
    elif any(p.parent == root / 'sourcedata' for p in mappings):
        raise ValueError(f'Missing legacy BIDS dataset description: {description}')
    phases = {}
    if (root / VERIFICATION).exists() or (root / VERIFICATION).is_symlink() or 'ADNIVerificationSHA256' in descriptor:
        sources['verification'] = root / VERIFICATION
        data = verification_record(root)
        phases = {row['IMAGE_ID']: row['SEARCH_PHASE'].replace(' ', '') for row in data['images']}
    records = {}
    for path in mappings:
        record = path.parent / SUBJECT
        if record.exists() or record.is_symlink():
            records[path] = record
            sources['record_' + path.parent.name] = record
    inputs = {name: dict(path=str(path), sha256=resident_sha(path)) for name, path in sources.items()}
    plans, skipped, seen = [], [], set()
    images = {}
    image_ids = set()
    for path in mappings:
        participant = read_participant(path)
        ptid = participant['SubjectID']
        if 'mapping_version' in participant:
            # Phase QC and clinical review follow the record key in saved receipts.
            inputs['record_' + path.parent.name] = inputs[path.stem]
        if path in records or 'mapping_version' in participant:
            selection = step3_subject(path, participant)
            if selection:
                phases.update({row['IMAGE_ID']: row['SEARCH_PHASE'].replace(' ', '') for row in selection['images']})
        for session in participant['Sessions']:
            epi, t1 = session['FMRI'], session['T1']
            iid, date = epi['ImageID'], epi['StudyDate']
            key = f'{ptid}:{date}:I{iid}'
            if iid in image_ids:
                raise ValueError(f'Duplicate Step 3 EPI Image ID: I{iid}')
            image_ids.add(iid)
            seen.add(key)
            if keys is not None and key not in keys:
                continue
            identity = dict(epi_key=key, ptid=ptid, subject=participant['BIDSSubjectID'][4:],
                            session=session['SessionID'][4:], epi_image_id=iid, t1_image_id=t1['ImageID'])
            bold, meta = _scan(root, participant, session, 'FMRI')
            bold_json = bold['BIDS_JSON_PATH']
            direction = meta.get('PhaseEncodingDirection')
            image = dict(identity, batch_id=session['BatchID'], date=date, t1_date=t1['StudyDate'],
                         bold_json_sha256=bold['JSON_SHA256'], slice_timing=recorded_value(meta.get('SliceTiming')),
                         phase_encoding_direction=recorded_value(direction), epi_correction=correction,
                         decision='skipped', sdc=None, reason=None, **timing_setting)
            images[f'I{iid}.json'] = image
            if timing != 'off' and meta.get('SliceTiming') in (None, []):
                image['reason'] = 'Missing SliceTiming'
                skipped.append(dict(identity, reason=image['reason'], bold_json=bold_json))
                continue
            anatomy, t1_meta = _scan(root, participant, session, 'T1')
            for scan in (bold, anatomy):
                if resident_sha(scan['BIDS_NIFTI_PATH']) != scan['NIFTI_SHA256']:
                    raise ValueError(f"Step 3 image differs from its participant mapping: {scan['BIDS_NIFTI_PATH']}")
            try:
                bound.inspect_header(bold['BIDS_NIFTI_PATH'], meta, 'EPI', require_phase=False,
                                     require_timing=timing != 'off')
                bound.inspect_header(anatomy['BIDS_NIFTI_PATH'], t1_meta, 'T1')
            except (ValueError, nib.filebasedimages.ImageFileError) as exc:
                image['reason'] = str(exc)
                skipped.append(dict(identity, reason=image['reason'], bold_json=bold_json))
                continue
            sdc = 'syn' if correction == 'on' and direction else 'none'
            image.update(decision='preprocess', sdc=sdc)
            if sdc == 'none':
                image['reason'] = 'EPI correction disabled' if correction == 'off' else 'Missing PhaseEncodingDirection'
            plans.append(dict(identity, date=date, t1_date=t1['StudyDate'], session_scheme='image_ids',
                              phase=phases.get(iid) or 'unknown', epi=bold, t1=anatomy, mapping=path.stem,
                              phase_encoding_direction=direction, epi_correction=correction, sdc=sdc, preprocessing_ready=True,
                              analysis_ready=False, **timing_setting))
    if not seen or (keys is not None and (not keys or not keys <= seen)):
        raise ValueError('Empty or unknown EPI keys in the Step 3 selection.')
    files = {name: json.dumps(image, indent=2, sort_keys=True, allow_nan=False) + '\n'
             for name, image in images.items()}
    hashes = {name: sha256(content.encode()).hexdigest() for name, content in files.items()}
    record = dict(version=VERSION, bids_root=str(root), inputs=inputs, epi_correction=correction,
                  plans=plans, skipped=skipped, image_records=hashes, **timing_setting)
    return record, files


def image_paths(folder, record):
    root = public_output(folder)
    return {f"I{item['epi_image_id']}.json":
            (folder if root == folder else participant(root, item['ptid'])) / IMAGE_DIR / f"I{item['epi_image_id']}.json"
            for item in [*record['plans'], *record['skipped']]}


def image_records(folder, record, *, keys=None):
    """Check the portable decision files against the original run inventory."""
    hashes = record.get('image_records')
    if hashes is None:
        return {}  # Older Step 4B studies only recorded the batch input list.
    paths = image_paths(folder, record)
    if hashes.keys() != paths.keys():
        raise ValueError('Step 4B image record inventory differs from the input list.')
    if keys is None:
        directories = {p.parent for p in paths.values()}
        if {p for directory in directories for p in directory.glob('*.json')} != set(paths.values()):
            raise ValueError('Step 4B image record inventory differs from the input list.')
    else:
        # Each worker only needs its own decision. The cohort and archive check every file.
        paths = {name: paths[name] for item in [*record['plans'], *record['skipped']] if item['epi_key'] in keys
                 for name in [f"I{item['epi_image_id']}.json"]}
    for name, path in paths.items():
        if path.resolve() != path or resident_sha(path) != hashes[name]:
            raise ValueError(f'Step 4B image record changed: {name}')
    return paths


def verified_plans(receipt, keys=None):
    """Read the frozen Step 4B input list or an explicitly supplied earlier binding."""
    record = read_json(receipt)
    if record.get('version') != VERSION:
        return bound.verified_plans(receipt, keys)
    image_records(Path(receipt).parent, record, keys=keys)
    for name, source in record['inputs'].items():
        path = Path(source['path'])
        if omitted_description(name, path):
            continue
        if path.resolve() != path or resident_sha(path) != source['sha256']:
            raise ValueError(f'Step 3 input changed: {path}')
    plans = [p for p in record['plans'] if keys is None or p['epi_key'] in keys]
    if keys is not None:
        available = {p['epi_key'] for p in [*plans, *record['skipped']]}
        if not keys <= available:
            raise ValueError('EPI key is missing from the Step 3 input list.')
    for plan in plans:
        bound._check_pair(plan, paired=True)
        if plan.get('slice_timing_correction', 'on') != record.get('slice_timing_correction', 'on'):
            raise ValueError('Slice timing correction differs from the Step 3 input list.')
        if plan['epi_correction'] != record['epi_correction']:
            raise ValueError('EPI correction differs from the Step 3 input list.')
    return record, plans


def verify_plan(receipt, key):
    if read_json(receipt).get('version') != VERSION:
        return bound.verify_plan(receipt, key)
    _, plans = verified_plans(receipt, {key})
    if not plans:
        raise ValueError('A skipped Step 3 pair cannot run.')
    plan, = plans
    return plan
