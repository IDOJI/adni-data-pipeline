"""Check downstream scan identities against the same selection used for binding."""
import json
from pathlib import Path

from _shared import sha
from s3b_image_selection.selection_identity import image_id, scan_date
from s5d_bids_identity import binding


def study_selection(study):
    cohort = study / '03-imaging/cohort.json'
    if cohort.is_file():
        record = json.loads(cohort.read_text())
        receipt = Path(record['receipt'])
        if sha(receipt) != record['sha256']:
            raise ValueError('The cohort binding receipt changed')
        bound = binding.proof_files(receipt)
        return Path(bound['inputs']['pairing_receipt']['path'])
    return study / '01-selection/images/07.run-manifest.json'


def session_index(study, sessions):
    if (not (study / 'metadata/bids_session_mapping.tsv').exists()
            and not any(s.removeprefix('ses-').startswith('EPII') for s in sessions)):
        return None  # Historical analysis archives can be read independently.
    receipt = study_selection(study)
    if not receipt.is_file():
        return None
    proof = binding.proof_files(receipt)
    if proof.get('kind') != 'image_pair_selection_v4':
        return None
    from s4_dcm2niix.convert import pair_mapping, selected_rows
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
