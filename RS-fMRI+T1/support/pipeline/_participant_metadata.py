"""Participant-level acquisition records shared by BIDS, preparation and batch merging."""
import re
from pathlib import Path

from support.pipeline._scan_contract import (PARTICIPANT, bids_metadata, image_id, original_stem,
                                             pair_session_id, pair_stem, scan_date)

ROLES = {'FMRI': 'EPI', 'T1': 'T1'}
HASHES = ('NiftiSHA256', 'OriginalJSONSHA256', 'BIDSJSONSHA256')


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
    _fields(data, ('SubjectID', 'BIDSSubjectID', 'Sessions'))
    ptid, sub, sessions = data['SubjectID'], data['BIDSSubjectID'], data['Sessions']
    if (not isinstance(ptid, str) or not PARTICIPANT.fullmatch(ptid)
            or sub != 'sub-' + ptid.replace('_', '') or not isinstance(sessions, list) or not sessions):
        raise ValueError('Invalid participant or empty session list.')
    acquisitions = {}
    bids_hashes = set()
    for session in sessions:
        _fields(session, ('SessionID', 'BatchID', 'FMRI', 'T1'))
        batch = session['BatchID']
        if (not isinstance(batch, str) or not batch.strip() or batch in ('.', '..')
                or re.search(r'[/\\\x00-\x1f]', batch)):
            raise ValueError('Invalid BatchID. Use a single batch name.')
        for role in ROLES:
            _fields(session[role], ('ImageID', 'StudyDate', 'OriginalStem', 'BIDSStem', *HASHES))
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
            source = (modality, day, scan['NiftiSHA256'], scan['OriginalJSONSHA256'])
            if iid in acquisitions and (role == 'FMRI' or acquisitions[iid] != source):
                raise ValueError(f'Duplicate or conflicting acquisition I{iid}.')
            acquisitions[iid] = source
            if scan['BIDSJSONSHA256'] in bids_hashes:
                raise ValueError('Duplicate BIDS JSON hash across paired scans.')
            bids_hashes.add(scan['BIDSJSONSHA256'])


def participant_records(evidence, batch_id):
    """Group conversion evidence by participant and session, retaining each session's hashes."""
    participants, sessions = {}, {}
    for row in evidence:
        sub, ses = Path(row['BIDS_NIFTI']).parts[:2]
        data = participants.setdefault(sub, dict(SubjectID=row['SOURCE_PTID'], BIDSSubjectID=sub, Sessions=[]))
        if data['SubjectID'] != row['SOURCE_PTID']:
            raise ValueError('Conflicting participant in conversion evidence.')
        if (sub, ses) not in sessions:
            sessions[sub, ses] = dict(SessionID=ses, BatchID=batch_id)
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
    for data in participants.values():
        validate_participant(data)
    return participants
