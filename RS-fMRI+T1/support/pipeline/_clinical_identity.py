"""Shared participant identity and reviewed slice timing evidence for Steps 6 and 7."""
import re


def ptid_from_sub(value):
    match = re.fullmatch(r'(?:sub-)?(?:ADNI)?(\d{3})_?S_?(\d{4,})', value, re.IGNORECASE)
    if not match:
        raise ValueError('Invalid imaging subject identifier')
    return match[1] + '_S_' + match[2]


def rid(row):
    participant = row.get('PTID') or row.get('Subject_ID') or row.get('ParticipantID')
    derived = int(ptid_from_sub(participant).split('_')[-1]) if participant else None
    raw = row.get('RID') or row.get('SUBJID')
    if raw and not re.fullmatch(r'\d+', str(raw).strip()):
        raise ValueError('Invalid clinical RID')
    explicit = int(raw) if raw else None
    if explicit is not None and derived is not None and explicit != derived:
        raise ValueError('Clinical PTID/RID identity conflict')
    if explicit is None and derived is None:
        raise ValueError('Clinical table requires PTID, RID or SUBJID')
    return derived if derived is not None else explicit


def st_fields(native):
    if native:
        return ['EPI_IMAGE_ID', 'PTID', 'MRI_STUDY_DATE', 'final_analysis_status',
                'final_slice_timing_class', 'full_dicom_recheck', 'nfq_usable_st', 'st_evidence_class']
    return ['IMAGE_ID', 'PTID', 'MRI_STUDY_DATE', 'ST_STATUS', 'EVIDENCE_REF']


def confirmed_absence(row, native):
    if not native:
        return row['ST_STATUS'] == 'confirmed_absent' and bool(row['EVIDENCE_REF'].strip())
    return (row['final_analysis_status'] == 'no_slice_timing_any_source'
            and row['final_slice_timing_class'] == 'no_slice_timing'
            and row['full_dicom_recheck'].strip().lower() in {'true', '1'}
            and row['nfq_usable_st'].strip().lower() in {'false', '0'}
            and row['st_evidence_class'] == 'not_found_anywhere')
