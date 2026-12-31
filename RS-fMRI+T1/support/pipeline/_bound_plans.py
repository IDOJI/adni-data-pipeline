"""Read and recheck BIDS identities and execution plans without running a study stage."""
from __future__ import annotations

import csv
import math
import re
from collections import defaultdict
from pathlib import Path

import nibabel as nib
import numpy as np

from support.pipeline import _scan_contract, _scanner_evidence as scanner
from support.pipeline._participant_metadata import (SUBJECT, mapping_files, participant_rows, read_participant,
                                                    read_subject, step3_selection)
from support.pipeline._scan_contract import SELECTION_VERSION, pair_session_id
from support.pipeline._shared import proof_files, read_json, resident, resident_sha as sha, true

VERSION = 'bids-image-pair-v4'
LEGACY_VERSION = 'bids-identity-scanner-v3'
NAMES = {'images': '02.image-validation.csv', 'files': '03.file-audit.csv',
         'epi': '04.epi-execution-manifest.csv', 'plans': '05.execution-plans.json',
         'summary': '06.summary.json', 'receipt': '07.binding-receipt.json'}


def read_csv(path):
    if not resident(path):
        raise ValueError(f'Unavailable CSV: {path}')
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError('Missing/duplicate CSV columns')
        rows = list(reader)
    if any(None in r or any(v is None for v in r.values()) for r in rows):
        raise ValueError('Malformed CSV')
    return rows


def iid(v):
    s = str(v).strip().lstrip('Ii')
    if not s.isdecimal():
        raise ValueError('Invalid Image ID')
    return s


def path_within(root, path):
    return Path(path).resolve().is_relative_to(Path(root).resolve())


def identity_fields(row):
    return row['PTID'], row['MRI_STUDY_DATE'], row['MODALITY'], iid(row['IMAGE_ID'])


def load_expected(paths):
    expected = defaultdict(list)
    for p in paths:
        rows = read_csv(p) if Path(p).suffix == '.csv' else read_json(p)
        if isinstance(rows, dict) and 'Sessions' in rows:
            rows = list(participant_rows(p))
        if not isinstance(rows, list):
            raise ValueError('Expected a conversion CSV or a source-mapping JSON list')
        for n, r in enumerate(rows, 1):
            image_id = iid(r.get('SOURCE_IMAGE_ID', r.get('image_id', '')))
            expected[image_id].append({
                'PTID': r.get('SOURCE_PTID', r.get('ptid', '')),
                'MRI_STUDY_DATE': r.get('STUDY_DATE', r.get('scan_date', '')),
                'MODALITY': r.get('MODALITY', r.get('modality', '')),
                'sha256': r.get('NIFTI_SHA256', r.get('sha256', '')),
                'evidence_file': str(Path(p).resolve()), 'evidence_row': n})
    return expected


def inspect_header(path, meta, modality, *, require_phase=True, require_timing=True):
    img = nib.load(path)
    shape = img.shape
    if len(shape) != (4 if modality == 'EPI' else 3) or any(n < 1 for n in shape):
        raise ValueError('Invalid NIfTI dimensionality')
    if not np.isfinite(img.affine).all() or not np.isfinite(img.header.get_zooms()).all():
        raise ValueError('Nonfinite NIfTI geometry')
    if modality == 'EPI':
        tr = meta.get('RepetitionTime')
        if isinstance(tr, bool) or not isinstance(tr, (int, float)) or not math.isfinite(tr) or tr <= 0:
            raise ValueError('Invalid JSON RepetitionTime')
        if img.header.get_xyzt_units()[1] != 'sec' or not np.isclose(tr, img.header.get_zooms()[3], atol=1e-5, rtol=0):
            raise ValueError('NIfTI/JSON TR or units mismatch')
        direction = scanner.slice_direction(img.header, meta, require_phase=require_phase, require_slice=require_timing)
        if require_timing:
            scanner.verify_slice_timing(shape, meta, direction)
    return 'x'.join(map(str, shape))


def inspect_file(root, sidecar, by_uid, expected, *, prepared=None):
    effective = (prepared or {}).get(sidecar, sidecar)
    record = {'BIDS_ROOT': str(root), 'JSON_PATH': str(effective), 'SOURCE_JSON_PATH': str(sidecar), 'NIFTI_PATH': '',
              'IMAGE_ID': '', 'PTID': '', 'MRI_STUDY_DATE': '', 'MODALITY': '',
              'SERIES_UID': '', 'SUBJECT': '', 'SESSION': '', 'NIFTI_SHA256': '',
              'JSON_SHA256': '', 'NIFTI_SHAPE': '', 'STATUS': 'pending',
              'REASON': '', 'HASH_EVIDENCE_FILE': '', 'HASH_EVIDENCE_ROW': ''}
    record.update({field: '' for field in scanner.FIELDS})
    try:
        if not path_within(root, sidecar) or not resident(sidecar):
            raise ValueError('Sidecar unavailable or symlink outside root')
        rel = sidecar.relative_to(root)
        sub = next((s[4:] for s in rel.parts if s.startswith('sub-')), '')
        ses = next((s[4:] for s in rel.parts if s.startswith('ses-')), '')
        if not re.fullmatch('[A-Za-z0-9]+', sub) or not re.fullmatch('[A-Za-z0-9]+', ses):
            raise ValueError('Invalid/missing BIDS subject or session entity')
        record.update(SUBJECT=sub, SESSION=ses)
        modality = 'T1' if sidecar.name.endswith('_T1w.json') else 'EPI'
        record['MODALITY'] = modality
        if modality == 'EPI' and not re.search(r'(?:^|_)task-rest(?:_|\.)', sidecar.name):
            raise ValueError('BOLD outside rest task')
        paths = [p for p in [sidecar.with_suffix('.nii.gz'), sidecar.with_suffix('.nii')] if p.exists()]
        if len(paths) != 1 or not resident(paths[0]) or not path_within(root, paths[0]):
            raise ValueError('Missing/ambiguous/nonresident NIfTI or symlink escape')
        nii = paths[0]; record['NIFTI_PATH'] = str(nii)
        meta = read_json(effective)
        uid = str(meta.get('SeriesInstanceUID', '')).strip()
        record['SERIES_UID'] = uid
        matches = by_uid.get(uid, []) if uid else []
        if len(matches) != 1:
            raise ValueError('Series UID missing, unmatched or ambiguous in source registry')
        source = matches[0]
        image_id = iid(source['IMAGE_ID'])
        record.update(IMAGE_ID=image_id, PTID=source['PTID'], MRI_STUDY_DATE=source['MRI_STUDY_DATE'])
        for field, key in scanner.FIELDS.items():
            record[field] = scanner.normalized(field, meta.get(key))
            if scanner.comparison(source, record, field) == 'mismatch':
                raise ValueError('Source/JSON scanner conflict:' + field)
        if source['MODALITY'] != modality:
            raise ValueError('Source/BIDS modality conflict')
        if sub not in (source['PTID'].replace('_', ''), 'ADNI' + source['PTID'].replace('_', '')):
            raise ValueError('Source/BIDS participant conflict')
        for k in ('ImageID', 'ImageUID', 'LONIImage'):
            if meta.get(k) is not None and iid(meta[k]) != image_id:
                raise ValueError('Image ID field contradicts source UID match')
        dt = str(meta.get('AcquisitionDateTime', '')).split('T')[0]
        if dt and dt != source['MRI_STUDY_DATE']:
            raise ValueError('Source/JSON acquisition date conflict')
        record['NIFTI_SHA256'] = sha(nii)
        record['JSON_SHA256'] = sha(effective)
        evidence = [e for e in expected.get(image_id, [])
                    if e['sha256'] == record['NIFTI_SHA256']
                    and (e['PTID'], e['MRI_STUDY_DATE'], e['MODALITY']) == identity_fields(source)[:3]]
        if not evidence:
            raise ValueError('No independent Image ID/date/modality and NIfTI hash evidence')
        e = evidence[0]
        record.update(HASH_EVIDENCE_FILE=e['evidence_file'], HASH_EVIDENCE_ROW=e['evidence_row'])
        record['NIFTI_SHAPE'] = inspect_header(nii, meta, modality)
        record['STATUS'] = 'verified'
        record['REASON'] = 'source_unique_UID_and_Image_ID_hash_evidence_and_header'
    except (ValueError, OSError, KeyError, TypeError, nib.filebasedimages.ImageFileError) as exc:
        record['REASON'] = str(exc)
        record['STATUS'] = 'pending'
    return record


def participant_descriptions(root):
    """Verify rootless Step 3 imports even when selection is supplied separately."""
    mappings = mapping_files(root)
    if not mappings or {p.parent for p in mappings} != set(root.glob('sub-*')):
        return False
    for path in mappings:
        if not resident(path) or not resident(path.parent / SUBJECT):
            return False
        mapping = read_participant(path)
        record = read_subject(path.parent, 'Step03', mapping['SubjectID'])
        if 'dataset_description' not in record:
            return False
        step3_selection(record, mapping, sha(path))
    return True


def bind(images, epis, roots, expected, *, prepared=None, participant_only=False):
    image_ids = [iid(r['IMAGE_ID']) for r in images]
    if len(set(image_ids)) != len(image_ids):
        raise ValueError('Duplicate source Image ID')
    by_id = dict(zip(image_ids, images))
    by_uid = defaultdict(list)
    for row in images:
        if row.get('SERIES_UID'):
            by_uid[row['SERIES_UID']].append(row)
    audit = []
    for root in roots:
        root = Path(root).resolve()
        description = root / 'dataset_description.json'
        if not participant_only and not resident(description):
            if description.is_symlink() or description.exists() or not participant_descriptions(root):
                continue
        for sidecar in sorted(root.glob('sub-*/ses-*/*/*.json')):
            if sidecar.name.endswith(('_T1w.json', '_bold.json')):
                audit.append(inspect_file(root, sidecar, by_uid, expected, prepared=prepared))
    grouped = defaultdict(list)
    for row in audit:
        if row['IMAGE_ID']:
            grouped[row['IMAGE_ID']].append(row)
    image_rows, verified = [], {}
    for image_id, source in by_id.items():
        found = grouped[image_id]
        valid = [r for r in found if r['STATUS'] == 'verified']
        signatures = {(r['NIFTI_SHA256'], r['JSON_SHA256']) for r in valid}
        # A contradictory copy is never hidden by choosing the first good copy.
        status = 'verified' if len(signatures) == 1 and len(valid) == len(found) else 'conflict' if found and (len(signatures) > 1 or valid) else 'pending'
        chosen = valid[0] if status == 'verified' else {}
        record = {**{k: source.get(k, '') for k in ('PTID', 'MRI_STUDY_DATE', 'MODALITY', 'IMAGE_ID', 'SERIES_UID')},
                  **{k: chosen.get(k, '') for k in scanner.FIELDS},
                  'BIDS_STATUS': status, 'OBSERVED_COPY_COUNT': len(found),
                  'BIDS_ROOT': chosen.get('BIDS_ROOT', ''),
                  'BIDS_NIFTI_PATH': chosen.get('NIFTI_PATH', ''), 'BIDS_JSON_PATH': chosen.get('JSON_PATH', ''),
                  'NIFTI_SHA256': chosen.get('NIFTI_SHA256', ''), 'JSON_SHA256': chosen.get('JSON_SHA256', ''),
                  'SUBJECT': chosen.get('SUBJECT', ''), 'SESSION': chosen.get('SESSION', ''),
                  'REASON': 'equivalent_verified_copies' if len(valid) > 1 and status == 'verified' else chosen.get('REASON', '') or 'no_unambiguous_resident_match'}
        image_rows.append(record)
        if status == 'verified':
            verified[image_id] = record
    linked, plans = [], []
    seen, seen_images = set(), set()
    for epi in epis:
        key, image_id = epi['EPI_KEY'], iid(epi['EPI_IMAGE_ID'])
        if key in seen or image_id in seen_images or image_id not in by_id or identity_fields(by_id[image_id])[:3] != (epi['PTID'], epi['MRI_STUDY_DATE'], 'EPI'):
            raise ValueError('EPI manifest/source identity conflict')
        seen.add(key)
        seen_images.add(image_id)
        t1_id = epi.get('PROPOSED_T1_IMAGE_ID', '')
        e, t = verified.get(image_id), verified.get(t1_id)
        reasons = []
        source_epi = by_id[image_id]
        if (not true(source_epi.get('ELIGIBLE')) or source_epi.get('QC_STATUS') != 'pass'
                or source_epi.get('EXCLUSION_REASONS')
                or source_epi.get('SOURCE_QC_STATUS', 'pass') != 'pass'):
            reasons.append('EPI_source_QC_pending_or_blocked')
        if 'DOWNLOAD_ELIGIBLE' in source_epi and not true(source_epi['DOWNLOAD_ELIGIBLE']):
            reasons.append('EPI_download_selection_held')
        if epi.get('EPI_SERIES_UID') and epi['EPI_SERIES_UID'] != source_epi.get('SERIES_UID'):
            reasons.append('EPI_source_series_uid_conflict')
        if not e: reasons.append('epi_BIDS_identity_pending')
        if not t: reasons.append('t1_BIDS_identity_pending_or_tied')
        if epi['T1_PAIRING_STATUS'] != 'same_day_proposed': reasons.append(epi['T1_PAIRING_STATUS'])
        if epi['EPI_METADATA_QC_STATE'] != 'documented': reasons.append('source_QC_pending')
        if true(epi['PAIRING_REVIEW_REQUIRED']): reasons.append('pairing_review_pending')
        if epi['PROTOCOL_SCOPE'] != 'GO_2_3': reasons.append('protocol_extension_pending')
        if t1_id:
            ti = by_id.get(t1_id, {})
            if (ti.get('PTID'), ti.get('MRI_STUDY_DATE'), ti.get('MODALITY')) != (epi['PTID'], epi['MRI_STUDY_DATE'], 'T1'):
                reasons.append('T1_subject_date_modality_conflict')
            if (not true(ti.get('ELIGIBLE')) or ti.get('QC_STATUS') != 'pass'
                    or ti.get('EXCLUSION_REASONS')
                    or ti.get('SOURCE_QC_STATUS', 'pass') != 'pass'):
                reasons.append('T1_source_QC_pending_or_blocked')
            if 'DOWNLOAD_ELIGIBLE' in ti and not true(ti['DOWNLOAD_ELIGIBLE']):
                reasons.append('T1_download_selection_held')
        scanner_states = {}
        if e and t:
            for field in scanner.FIELDS:
                # Compare physical evidence across files and all available source evidence.
                state = scanner.comparison(e, t, field)
                scanner_states[field] = state
                values = {scanner.normalized(field, r.get(field)) for r in (e, t, source_epi, ti)} - {''}
                if len(values) > 1:
                    reasons.append('pair_scanner_mismatch:' + field)
                elif state == 'unknown' and field in {'MANUFACTURER', 'FIELD_STRENGTH'}:
                    reasons.append('pair_scanner_unverified:' + field)
        ready = not reasons
        row = {**epi, 'VERIFIED_BIDS_BOLD_PATH': e['BIDS_NIFTI_PATH'] if e else '',
               'VERIFIED_BIDS_T1_PATH': t['BIDS_NIFTI_PATH'] if t else '',
               'BIDS_IDENTITY_STATUS': 'verified' if e and t else 'pending',
               'PHYSICAL_SCANNER_COMPARISON': ';'.join(k + ':' + v for k, v in scanner_states.items()),
               'PREPROCESSING_READY': ready, 'ANALYSIS_READY': False,
               'READINESS_BLOCKERS': ';'.join(reasons) if reasons else 'postprocessing_and_scientific_QC_pending'}
        linked.append(row)
        if ready:
            plans.append({'epi_key': key, 'ptid': epi['PTID'], 'epi_image_id': image_id,
                          't1_image_id': t1_id, 'date': epi['MRI_STUDY_DATE'],
                          'phase': by_id[image_id]['SEARCH_PHASE'].replace(' ', ''),
                          'subject': e['SUBJECT'], 'session': e['SESSION'],
                          'epi': e, 't1': t, 'preprocessing_ready': True, 'analysis_ready': False})
    return image_rows, audit, linked, plans


def _check_pair(plan, paired):
    if plan.get('preprocessing_ready') is not True:
        raise ValueError('EPI is pending or not authorized by the verified pairing artifact')
    if paired and (plan.get('session_scheme') != 'image_ids'
                   or plan['subject'] != plan['ptid'].replace('_', '')
                   or 'ses-' + plan['session'] != pair_session_id(plan['epi_image_id'], plan['t1_image_id'])):
        raise ValueError('Execution plan identifier conflicts with its pair')
    for name in ('epi', 't1'):
        r = plan[name]
        if (r['PTID'], r['MRI_STUDY_DATE']) != (plan['ptid'], plan['t1_date' if paired and name == 't1' else 'date']):
            raise ValueError('Execution plan participant/date conflict')
        if r['IMAGE_ID'] != plan[name + '_image_id']:
            raise ValueError('Execution plan Image ID conflict')
        if sha(r['BIDS_NIFTI_PATH']) != r['NIFTI_SHA256'] or sha(r['BIDS_JSON_PATH']) != r['JSON_SHA256']:
            raise ValueError('Verified source BIDS changed after binding')
        if read_json(r['BIDS_JSON_PATH']).get('SeriesInstanceUID') != r['SERIES_UID']:
            raise ValueError('Verified source Series UID changed')


def validation_sources(*producers):
    """Pin the data readers used downstream and keep producer fingerprints for provenance."""
    readers = {'code': __file__, 'scanner_code': scanner.__file__, 'scan_contract_code': _scan_contract.__file__}
    return {
        'producer_sources': {Path(p).name: sha(p) for p in producers},
        **{name: {'path': str(Path(path).resolve()), 'sha256': sha(path)} for name, path in readers.items()},
    }


def verified_plans(receipt, keys=None):
    """Recheck shared evidence once, then verify the files for each requested acquisition."""
    proof = proof_files(receipt)
    if proof.get('version') not in (VERSION, LEGACY_VERSION):
        raise ValueError('Unsupported binding artifact version')
    paired = proof['version'] == VERSION
    for name, entry in proof['inputs'].items():
        if name.startswith(('preparation_', 'original_json_', 'prepared_json_', 'step2_json_', 'archived_json_')):
            path = Path(entry['path'])
            if path.resolve() != path:
                raise ValueError('Redirected Step 4A metadata.')
    if 'producer_sources' in proof:
        # The Step 4A scripts never run during consumption. Match the installed
        # readers by filename and digest even if the checkout has been moved.
        current = validation_sources()
        keys_to_check = ('code', 'scanner_code', 'scan_contract_code')
        valid = all(Path(proof[k]['path']).name == Path(current[k]['path']).name for k in keys_to_check)
        if valid and any(proof[k]['sha256'] != current[k]['sha256'] for k in keys_to_check):
            from support.pipeline._participant_metadata import compatible_binding_readers

            valid = compatible_binding_readers(proof, current)
    else:
        validators = ('code', 'legacy_code', 'scanner_code') if paired else ('code', 'scanner_code')
        valid = all(resident(proof[k]['path']) and sha(proof[k]['path']) == proof[k]['sha256'] for k in validators)
    if not valid:
        raise ValueError('Binding validation code changed after artifact creation. Run Step 4A in a fresh binding folder.')
    proof_files(proof['inputs']['pairing_receipt']['path'])
    plans = read_json(proof['outputs']['plans']['path'])
    if keys is not None:
        plans = [p for p in plans if p['epi_key'] in keys]
        if {p['epi_key'] for p in plans} != keys:
            raise ValueError('Unverified EPI key. EPI is pending or not authorized by the verified pairing artifact.')
    if len({p['epi_key'] for p in plans}) != len(plans):
        raise ValueError('Duplicate EPI key in execution plans.')
    for plan in plans:
        _check_pair(plan, paired)
    return proof, plans


def verify_plan(receipt, epi_key):
    _, plans = verified_plans(receipt, {epi_key})
    return plans[0]
