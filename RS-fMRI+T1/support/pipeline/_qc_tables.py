"""Shared source QC table parsing and NFQ identity matching."""
import csv
import math
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path


def text(value):
    return str(value or '').strip()


def integer_id(value, prefix=''):
    raw = text(value)
    if not raw:
        return ''
    if prefix and raw.upper().startswith(prefix):
        raw = raw[1:]
    if not re.fullmatch(r'\d+', raw):
        raise ValueError(f'Invalid integer identifier {value!r}')
    return str(int(raw))


def date_key(value):
    raw = text(value)
    if not raw:
        return ''
    for fmt, candidate in (('%Y-%m-%d', raw[:10]), ('%Y%m%d', raw),
                           ('%m/%d/%Y', raw)):
        try:
            return datetime.strptime(candidate, fmt).strftime('%Y-%m-%d')
        except ValueError:
            pass
    raise ValueError(f'Invalid scan date {value!r}')


def modality(value):
    value = text(value).upper()
    if value in {'T1W', 'MT1', 'T1'}:
        return 'T1'
    if value in {'BOLD', 'EPB', 'FMRI'}:
        return 'EPI'
    return ''


def selected(value):
    value = text(value).upper()
    if value in {'TRUE', '1'}:
        return 'TRUE'
    if value in {'FALSE', '0'}:
        return 'FALSE'
    if not value:
        return ''
    raise ValueError(f'Unexpected SERIES_SELECTED: {value!r}')


def read_source(path):
    with Path(path).open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames
        rows, seen, duplicates = [], set(), 0
        for row_number, row in enumerate(reader, 1):
            signature = tuple(row[k] for k in fields)
            if signature in seen:
                duplicates += 1
                continue
            seen.add(signature)
            rows.append((row_number, row))
    return rows, duplicates


def normalize(source, row, row_number):
    if source == 'MRIQC':
        ptid = text(row['ParticipantID'])
        return dict(
            IMAGE_ID=integer_id(row['image_id'], 'I'), PTID=ptid,
            RID=integer_id(ptid.split('_')[-1]),
            MRI_STUDY_DATE=date_key(row['StudyDate']),
            MODALITY=modality(row['SeriesType']), SERIES_UID=text(row['SeriesInstanceUID']),
            STUDY_UID=text(row['StudyInstanceUID']),
            LONI_STUDY=integer_id(row['LONIStudy'], 'S'),
            LONI_SERIES=integer_id(row['LONISeries'], 'S'),
            SERIES_NUMBER=integer_id(row['SeriesNumber']),
            MRI_PROTOCOL_PHASE=text(row['MRIProtocolPhase']),
            SPINE_SERIES_TYPE=text(row['SeriesType']), SPINE_DESCRIPTION=text(row.get('SeriesDescription')),
            SPINE_MANUFACTURER=text(row.get('ScannerManufacturer')), SPINE_SCANNER_MODEL=text(row.get('ScannerModel')),
            SPINE_FIELD_STRENGTH=text(row.get('MagneticFieldStrength')),
            QUALITY='', SERIES_SELECTED='', STUDY_OVERALLPASS='',
            PROTOCOL_STATUS='', STUDY_PROTOCOL_STATUS='', COMMENTS='',
            SOURCE=source, SOURCE_ROW=row_number)
    if source == 'ADNI3_QC':
        return dict(
            IMAGE_ID=integer_id(row['LONI_IMAGE'], 'I'), PTID=text(row['PTID']),
            RID=integer_id(row['RID']), MRI_STUDY_DATE=date_key(row['SERIES_DATE']),
            MODALITY=modality(row['SERIES_TYPE']), SERIES_UID=text(row['SERIESINSTANCEUID']),
            STUDY_UID=text(row['STUDYINSTANCEUID']),
            LONI_STUDY=integer_id(row['LONI_STUDY'], 'S'),
            LONI_SERIES=integer_id(row['LONI_SERIES'], 'S'), SERIES_NUMBER='',
            MRI_PROTOCOL_PHASE='', QUALITY=text(row['SERIES_QUALITY']),
            SERIES_SELECTED=selected(row['SERIES_SELECTED']),
            STUDY_OVERALLPASS=text(row['STUDY_OVERALLPASS']),
            PROTOCOL_STATUS=text(row['PROTOCOL_STATUS']),
            STUDY_PROTOCOL_STATUS=text(row['STUDY_PROTOCOL_STATUS']),
            COMMENTS='; '.join(text(row[k]) for k in ('SERIES_COMMENTS', 'PROTOCOL_COMMENTS',
                                                     'STUDY_COMMENTS', 'STUDY_PROTOCOL_COMMENT') if text(row[k])),
            SOURCE=source, SOURCE_ROW=row_number)
    if source == 'GO2_QC':
        return dict(
            IMAGE_ID=integer_id(row['loni_image'], 'I'), PTID='', RID=integer_id(row['RID']),
            MRI_STUDY_DATE=date_key(row['series_date']), MODALITY=modality(row['series_type']),
            SERIES_UID='', STUDY_UID='',
            LONI_STUDY=integer_id(row['loni_study'], 'S'),
            LONI_SERIES=integer_id(row['loni_series'], 'S'),
            SERIES_NUMBER=integer_id(row['series_number']), MRI_PROTOCOL_PHASE='',
            QUALITY=text(row['series_quality']), SERIES_SELECTED=selected(row['series_selected']),
            STUDY_OVERALLPASS=text(row['study_overallpass']),
            PROTOCOL_STATUS='', STUDY_PROTOCOL_STATUS='',
            COMMENTS='; '.join(text(row[k]) for k in ('series_comments', 'study_comments') if text(row[k])),
            SOURCE=source, SOURCE_ROW=row_number)
    ptid = text(row['SUBJECTID'])
    return dict(IMAGE_ID=integer_id(row['IMAGEID'], 'I'), PTID=ptid,
                RID=integer_id(ptid.split('_')[-1]), MRI_STUDY_DATE=date_key(row['SCANDATE']),
                SOURCE=source, SOURCE_ROW=row_number, DELETION_DATE=date_key(row['DELETEDATE']))


def seconds(value):
    raw = text(value)
    if not raw:
        return None
    parts = raw.split(':')
    if len(parts) != 3:
        return None
    try:
        h, m, s = map(float, parts)
    except ValueError:
        return None
    if not all(math.isfinite(v) for v in (h, m, s)) or not (0 <= h < 24 and 0 <= m < 60 and 0 <= s < 60):
        return None
    return 3600 * h + 60 * m + s


def map_raw_nfq(spine_rows, raw_sources):
    """Return per-image evidence, ambiguous/identity holds, and raw-row audit.

    Composite match is exact RID/date/series number and absolute time <= 1s.
    Explicit image IDs are never silently replaced by a composite-key match.
    """
    spine, uids, composite = {}, defaultdict(set), defaultdict(list)
    for row in spine_rows:
        iid = integer_id(row['image_id'], 'I')
        item = dict(image_id=iid, ptid=row['ParticipantID'],
                    rid=integer_id(row['ParticipantID'].split('_')[-1]),
                    date=date_key(row['StudyDate']), number=integer_id(row['SeriesNumber']),
                    time=seconds(row['SeriesTime']), uid=text(row['SeriesInstanceUID']),
                    is_epi=row['SeriesType'].upper() == 'BOLD')
        if iid in spine:
            raise ValueError('Duplicate MRIQC image ID: ' + iid)
        spine[iid] = item
        if item['uid']:
            uids[item['uid']].add(iid)
        if item['is_epi']:
            composite[(item['rid'], item['date'], item['number'])].append(item)
    evidence, holds, audit = defaultdict(list), defaultdict(list), []
    for source, rows in raw_sources.items():
        for row_number, row in rows:
            iid = integer_id(row.get('LONIImage', ''), 'I')
            uid = text(row.get('SeriesInstanceUID', ''))
            ptid = text(row.get('ParticipantID', ''))
            rid = integer_id(row.get('RID', '')) or (integer_id(ptid.split('_')[-1]) if ptid else '')
            dt = date_key(row.get('StudyDate') or row.get('SERIESDATE') or row.get('SCANDATE'))
            series_number = integer_id(row.get('SeriesNumber') or row.get('SERIESNUMBER'))
            tm = seconds(row.get('SeriesTime') or row.get('SERIESTIME'))
            quality = text(row.get('OVERALLQC', ''))
            ref = f'{source}:{row_number}'
            targets, method, reason = [], '', ''
            if iid:
                method = 'image-id'
                targets = [iid] if iid in spine else []
                if not targets and uid and uids.get(uid):
                    for other in uids[uid]:
                        holds[other].append((ref, 'explicit_image_id_not_found_uid_points_elsewhere'))
                    reason = 'explicit_image_id_not_found_uid_points_elsewhere'
                elif not targets:
                    reason = 'image_id_not_in_mriqc'
            elif uid:
                method = 'series-uid'
                targets = sorted(uids.get(uid, set()))
                if not targets:
                    reason = 'series_uid_not_in_mriqc'
            else:
                method = 'rid-date-series-number-time'
                if not rid or not dt or not series_number or tm is None:
                    reason = 'incomplete_composite_key'
                else:
                    targets = [x['image_id'] for x in composite[(rid, dt, series_number)]
                               if x['time'] is not None and abs(tm - x['time']) <= 1.0]
                    if not targets:
                        reason = 'no_composite_candidate_within_one_second'
            targets = sorted(set(targets), key=int)
            if len(targets) > 1:
                reason = 'ambiguous_multiple_image_targets'
                for target in targets:
                    holds[target].append((ref, reason))
            elif len(targets) == 1:
                target = targets[0]
                item = spine[target]
                identity_errors = []
                if not item['is_epi']:
                    identity_errors.append('target_not_bold')
                if not rid or not dt:
                    identity_errors.append('missing_rid_or_date')
                if rid and rid != item['rid']:
                    identity_errors.append('rid_mismatch')
                if dt and dt != item['date']:
                    identity_errors.append('date_mismatch')
                if ptid and ptid != item['ptid']:
                    identity_errors.append('ptid_mismatch')
                if uid and item['uid'] and uid != item['uid']:
                    identity_errors.append('series_uid_mismatch')
                    for other in uids.get(uid, set()):
                        holds[other].append((ref, 'uid_points_to_different_explicit_image_id'))
                if identity_errors:
                    reason = 'identity_conflict:' + ','.join(identity_errors)
                    holds[target].append((ref, reason))
                else:
                    reason = 'matched'
                    evidence[target].append(dict(source=source, row=row_number, ref=ref,
                                                 quality=quality, method=method,
                                                 quality_field_present='OVERALLQC' in row))
            audit.append(dict(NFQ_SOURCE=source, NFQ_SOURCE_ROW=row_number,
                              NFQ_IMAGE_ID=iid, NFQ_RID=rid, NFQ_DATE=dt,
                              NFQ_OVERALLQC=quality, NFQ_MATCH_METHOD=method,
                              CANDIDATE_IMAGE_IDS=';'.join(targets), NFQ_MATCH_STATUS=reason))
    return spine, evidence, holds, audit
