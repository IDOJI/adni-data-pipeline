"""Check downstream scan identities against the same selection used for binding."""
from datetime import date
import re
from pathlib import Path
import json

from support.start._step_paths import merge_receipt, processing_path, processing_subjects, selected_data, step_path, study_folders
from support.pipeline._shared import proof_files, read_json, sha
from support.pipeline import _scan_contract as _selection_identity
image_id = _selection_identity.image_id
scan_date = _selection_identity.scan_date


def merge_mapping(study):
    """Read the session map from the owning cohort or selection, including earlier studies."""
    receipt = merge_receipt(study)
    if receipt.is_file():
        return receipt.with_name('bids_session_mapping.tsv')
    current = selected_data(study) / 'bids_session_mapping.tsv'
    legacy = study_folders(study).metadata / 'bids_session_mapping.tsv'
    return legacy if not current.exists() and legacy.is_file() else current


def study_selection(study):
    cohort = processing_path(study, 'Step04B') / 'cohort.json'
    if cohort.is_file():
        record = json.loads(cohort.read_text())
        receipt = Path(record['receipt'])
        if sha(receipt) != record['sha256']:
            raise ValueError('The cohort binding receipt changed')
        from support.pipeline._preprocessing_inputs import VERSION
        if read_json(receipt).get('version') != VERSION:
            bound = proof_files(receipt)
            return Path(bound['inputs']['pairing_receipt']['path'])
    return selected_data(study) / '07.run-manifest.json'


def study_quality(study):
    receipt = study_selection(study)
    if receipt.is_file():
        proof = proof_files(receipt)
        if 'verification' in proof['inputs']:
            return Path(proof['outputs']['quality_receipt']['path']).parent
    folder = selected_data(study) / 'source-qc'
    return folder if folder.is_dir() else step_path(study, 'Step01') / 'source-qc'


def session_index(study, sessions):
    sessions = {s.removeprefix('ses-') for s in sessions}
    if (not merge_mapping(study).exists()
            and not any(s.removeprefix('ses-').startswith('EPII') for s in sessions)):
        return None  # Historical analysis archives can be read independently.
    records = processing_subjects(study, 'Step04B')
    if len(records) > 1:
        from support.start._imaging import cohort_inputs

        index = {}
        for folder in records.values():
            if not any((folder / 'results' / folder.parents[1].name / session / 'pair_metadata.json').is_file()
                       for session in sessions):
                continue
            if not (folder / 'cohort.json').is_file():
                continue
            _, plans = cohort_inputs(folder)
            for plan in plans:
                key = 'sub-' + plan['subject'], 'ses-' + plan['session']
                if key in index:
                    raise ValueError('Duplicate participant session.')
                index[key] = dict(subject_id=plan['ptid'], epi_image_id='I' + plan['epi_image_id'],
                                  t1_image_id='I' + plan['t1_image_id'], epi_date=plan['date'],
                                  t1_date=plan['t1_date'])
        return index
    cohort = processing_path(study, 'Step04B') / 'cohort.json'
    if cohort.is_file():
        from support.pipeline._preprocessing_inputs import VERSION
        from support.start._imaging import cohort_inputs
        if read_json(read_json(cohort)['receipt']).get('version') == VERSION:
            _, plans = cohort_inputs(cohort.parent)
            return {('sub-' + p['subject'], 'ses-' + p['session']): dict(
                subject_id=p['ptid'], epi_image_id='I' + p['epi_image_id'], t1_image_id='I' + p['t1_image_id'],
                epi_date=p['date'], t1_date=p['t1_date']) for p in plans}
    receipt = study_selection(study)
    if not receipt.is_file():
        return None
    proof = proof_files(receipt)
    if proof.get('kind') != 'image_pair_selection_v4':
        return None
    from support.pipeline import _scan_contract as _convert_dicom
    pair_mapping = _convert_dicom.pair_mapping
    selected_rows = _convert_dicom.selected_rows
    rows = pair_mapping(proof, selected_rows(proof))
    return {(row['bids_subject_id'], row['bids_session_id']): row for row in rows}


def mapped_scan(index, sub, ses, epi_id, epi_date, *, t1_id=None, t1_date=None):
    """Return the approved row after checking the supplied scan evidence."""
    if index is None:
        if ses.startswith('ses-EPII'):
            raise ValueError('Missing Step 1 mapping for an Image ID session')
        return None
    row = index.get((sub, ses))
    if (row is None or row['epi_image_id'] != 'I' + image_id(epi_id)
            or row['epi_date'] != scan_date(epi_date)):
        raise ValueError('EPI identity or acquisition date differs from the Step 1 session mapping')
    if t1_id is not None and (row['t1_image_id'] != 'I' + image_id(t1_id)
                              or row['t1_date'] != scan_date(t1_date)):
        raise ValueError('T1 identity or acquisition date differs from the Step 1 session mapping')
    return row


def mapped_pair(index, metadata):
    return mapped_scan(index, 'sub-' + metadata['subject'], 'ses-' + metadata['execution_session_label'],
                       metadata['epi_image_id'], metadata['epi_date'],
                       t1_id=metadata['mt1_image_id'], t1_date=metadata['mt1_date'])


PAIRED_SESSION_SCHEME = 'paired-acquisition-dates-v2'
IMAGE_ID_SCHEME = 'image_ids'


def _acquisition_date(value):
    try:
        if date.fromisoformat(value).isoformat() == value:
            return value
    except (TypeError, ValueError):
        pass
    raise ValueError('Expected an actual acquisition date in YYYY-MM-DD format')


def verified_pair_dates(plan):
    """Return the acquisition date of each image in the verified pair."""
    epi = _acquisition_date(plan['epi'].get('MRI_STUDY_DATE'))
    t1 = _acquisition_date(plan['t1'].get('MRI_STUDY_DATE'))
    if plan.get('date', epi) != epi:
        raise ValueError('EPI acquisition date differs from the verified plan')
    if plan.get('t1_date', t1) != t1:
        raise ValueError('T1 acquisition date differs from the verified plan')
    return epi, t1


def paired_session_label(epi_date, t1_date):
    epi = _acquisition_date(epi_date).replace('-', '')
    t1 = _acquisition_date(t1_date).replace('-', '')
    # The validator bundled with fMRIPrep 25.2.7 treats any 'T1w' in a BOLD filename as anatomical.
    return f'EPI{epi}T1W{t1}'


def execution_session(plan, cfg=None):
    """Name a new pair, or verify the session recorded in an existing runtime."""
    if plan.get('session_scheme') == IMAGE_ID_SCHEME:
        verified_pair_dates(plan)
        epi, t1 = plan['epi_image_id'], plan['t1_image_id']
        if not all(re.fullmatch(r'[0-9]+', value) for value in (epi, t1)):
            raise ValueError('Invalid Image ID in the verified pair')
        expected = f'EPII{epi}T1I{t1}'
        if plan['session'] != expected or (cfg is not None and cfg.get('execution_session_scheme') != IMAGE_ID_SCHEME):
            raise ValueError('Image ID session differs from the verified pair')
    elif cfg is None or cfg.get('execution_session_scheme') == PAIRED_SESSION_SCHEME:
        expected = paired_session_label(*verified_pair_dates(plan))
    elif cfg.get('execution_session_scheme') == 'paired-acquisition-dates-v1':
        expected = paired_session_label(*verified_pair_dates(plan)).replace('T1W', 'T1w')
    elif 'execution_session_scheme' not in cfg:
        expected = plan.get('session')
        if not isinstance(expected, str) or not re.fullmatch(r'[A-Za-z0-9]+', expected):
            raise ValueError('Invalid original BIDS session in the verified plan')
    else:
        raise ValueError('Unknown execution session scheme')
    if cfg is not None:
        runs = cfg.get('runs', [])
        if not isinstance(runs, list) or len(runs) != 1:
            raise ValueError('One isolated EPI/T1 pair per runtime is required')
        if runs[0].get('session') != expected:
            raise ValueError('Configuration session does not match the verified EPI/T1 pairing')
    return expected


def pair_id_for_dates(epi_date, mt1_date):
    epi = date.fromisoformat(epi_date)
    mt1 = date.fromisoformat(mt1_date)
    return f'EPI_{epi:%Y%m%d}_MT1_{mt1:%Y%m%d}'


def archive_id(plan, dates):
    if plan.get('session_scheme') == 'image_ids':
        from support.pipeline._scan_contract import pair_session_id
        label = pair_session_id(plan['epi_image_id'], plan['t1_image_id']).removeprefix('ses-')
        if label != plan['session']:
            raise ValueError('Session label disagrees with verified EPI/T1 Image IDs')
        return label
    return pair_id_for_dates(*dates)
