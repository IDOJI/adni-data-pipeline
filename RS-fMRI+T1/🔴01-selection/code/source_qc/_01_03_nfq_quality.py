"""Research NFQ matching rules, independent of slice-timing availability."""
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from support.pipeline._qc_tables import date_key, integer_id, map_raw_nfq, seconds, text


def candidate_qc(candidates, spine, evidence, holds):
    output = []
    for candidate in candidates:
        if candidate['MODALITY'] != 'EPI':
            continue
        iid = integer_id(candidate['IMAGE_ID'], 'I')
        ev, issues = evidence.get(iid, []), list(holds.get(iid, []))
        if iid not in spine:
            issues.append(('', 'candidate_absent_from_mriqc'))
        else:
            item = spine[iid]
            if item['ptid'] != candidate['PTID'] or item['date'] != candidate['MRI_STUDY_DATE']:
                issues.append(('', 'candidate_mriqc_identity_conflict'))
            if candidate.get('SERIES_UID') and item['uid'] != candidate['SERIES_UID']:
                issues.append(('', 'candidate_mriqc_uid_conflict'))
        grades = {x['quality'] for x in ev} - {''}
        if len(grades) > 1:
            issues.append(('', 'conflicting_raw_overallqc_values'))
        grade = next(iter(grades)) if len(grades) == 1 else ';'.join(sorted(grades))
        if issues:
            status, reason = 'hold', ';'.join(sorted({x[1] for x in issues}))
        elif grade == '4':
            status, reason = 'fail', 'raw_overallqc_4'
        elif grade in {'1', '2', '3'}:
            status, reason = 'pass', 'raw_overallqc_1_2_3'
        elif not ev:
            status, reason = 'unknown', 'no_unique_raw_nfq_match'
        elif not any(item['quality_field_present'] for item in ev):
            status, reason = 'unknown', 'raw_overallqc_column_absent'
        elif not grade:
            status, reason = 'unknown', 'raw_overallqc_blank'
        else:
            status, reason = 'unknown', 'raw_overallqc_undefined_value'
        output.append(dict(
            IMAGE_ID=iid, PTID=candidate['PTID'], MRI_STUDY_DATE=candidate['MRI_STUDY_DATE'],
            NFQ_RAW_QC_STATUS=status, NFQ_RAW_OVERALLQC=grade, NFQ_RAW_REASON=reason,
            NFQ_RAW_SOURCE_ROWS=';'.join(sorted({x['ref'] for x in ev} | {x[0] for x in issues if x[0]})),
            NFQ_RAW_MATCH_METHODS=';'.join(sorted({x['method'] for x in ev})),
            NFQ_RAW_MATCH_COUNT=len(ev),
            PREVIOUS_NFQ_OVERALLQC=candidate.get('NFQ_OVERALLQC', ''),
            PREVIOUS_NFQ_ST_USABLE=candidate.get('NFQ_ST_USABLE', ''),
            NFQ_RAW_ADDED_QC_EVIDENCE=bool(grade and not candidate.get('NFQ_OVERALLQC', ''))))
    return output
