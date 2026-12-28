"""Image ID and actual scan date shared by selection and historical reconciliation."""
from datetime import datetime
import re

VERSION = 'image_pair_selection_v4'
MAPPING_FIELDS = ('subject_id', 'bids_subject_id', 'bids_session_id', 'epi_image_id', 't1_image_id',
                  'epi_date', 't1_date', 'interval_days', 'epi_visit', 't1_visit')


def image_id(value):
    token = str(value).strip()
    if not re.fullmatch(r'[Ii]?[0-9]+', token):
        raise ValueError('Image ID must be a numeric LONI image identifier')
    token = token.removeprefix('I').removeprefix('i')
    return str(int(token))


def pair_session_id(epi_image_id, t1_image_id):
    return f'ses-EPII{image_id(epi_image_id)}T1I{image_id(t1_image_id)}'


def scan_date(value):
    token = str(value).strip()
    for fmt in ('%Y-%m-%d', '%Y%m%d', '%m/%d/%Y', '%m/%d/%Y %H:%M:%S'):
        try:
            return datetime.strptime(token, fmt).date().isoformat()
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(token).date().isoformat()
    except ValueError as exc:
        raise ValueError('Missing or invalid actual acquisition date; VISCODE is not a date substitute') from exc
