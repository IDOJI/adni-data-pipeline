"""Read the phase-encoding evidence used in preparation and cohort review."""
from pathlib import Path
from collections import defaultdict
import csv
from hashlib import sha256
import json

import nibabel as nib
import numpy as np

from support.pipeline._shared import sha, unchanged
from support.pipeline import _qc_tables as qc


def source_tables(proof):
    receipt = proof['inputs'].get('source_qc_receipt')
    if not receipt:
        return {}
    path = Path(receipt['path'])
    artifact = json.loads(path.read_text())
    summary = path.with_name('qc_registry_summary.json')
    digest = artifact.get('outputs_sha256', {}).get(summary.name)
    if not digest:
        return {}
    raw = summary.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError('Step 1 QC source registry changed.')
    sources = json.loads(raw)['sources']
    if 'GO2_QC' not in sources:
        return {}
    tables = {}
    for role in ('GO2_QC', 'MRIQC'):
        source = Path(sources[role]['path']).resolve()
        digest = sources[role]['sha256']
        if artifact['inputs_sha256'].get(str(source)) != digest:
            raise ValueError(f'{role} differs from the Step 1 QC input.')
        tables[role] = dict(path=str(source), sha256=digest)
    return tables


def selected_source_rows(path, column, image_ids):
    rows = defaultdict(list)
    with Path(path).open(newline='', encoding='utf-8-sig') as stream:
        table = csv.DictReader(stream)
        if len(set(table.fieldnames or ())) != len(table.fieldnames or ()):
            raise ValueError('Duplicate columns in Step 1 QC table.')
        for number, row in enumerate(table, 1):
            iid = qc.text(row.get(column)).upper().removeprefix('I').lstrip('0')
            if iid in image_ids:
                rows[iid].append((number, row))
    return rows


def phase_axis(nifti, meta, direction, *, check_axis=True):
    image = nib.load(nifti)
    forms = [affine for affine, code in (image.get_qform(coded=True), image.get_sform(coded=True)) if code]
    if not forms or any(not np.isfinite(affine).all() for affine in forms):
        raise ValueError('Missing or invalid NIfTI spatial orientation.')
    axes = [nib.aff2axcodes(affine) for affine in forms]
    if any(None in codes or codes != axes[0] for codes in axes):
        raise ValueError('Ambiguous or conflicting NIfTI spatial orientation.')
    orientation = axes[0]
    axis = next(i for i, code in enumerate(orientation) if code in ('A', 'P'))
    name = 'ijk'[axis]
    freq, encoded, slices = image.header.get_dim_info()
    if check_axis and (encoded not in (None, axis) or meta.get('PhaseEncodingAxis') not in (None, name)
                       or axis in (freq, slices) or meta.get('SliceEncodingDirection') in (name, name + '-')):
        raise ValueError('Mayo direction conflicts with the phase-encoding axis.')
    endpoint = {'AP': 'P', 'PA': 'A'}[direction]
    return name if orientation[axis] == endpoint else name + '-'


def resolve_direction(nifti, meta, record, mayo, mriqc, *, comparing=False):
    if len(mayo) != 1 or len(mriqc) != 1:
        raise ValueError('No unique Mayo QC and MRIQC match for this Image ID.')
    number, row = mayo[0]
    go2 = qc.normalize('GO2_QC', row, number)
    spine = qc.normalize('MRIQC', mriqc[0][1], mriqc[0][0])
    expected = (record['SOURCE_IMAGE_ID'], record['SOURCE_PTID'], record['STUDY_DATE'], 'EPI', record['SERIES_UID'])
    if (tuple(spine[k] for k in ('IMAGE_ID', 'PTID', 'MRI_STUDY_DATE', 'MODALITY', 'SERIES_UID')) != expected
            or not spine['SERIES_UID'] or meta.get('SeriesInstanceUID') != spine['SERIES_UID']
            or meta.get('ImageID') != spine['IMAGE_ID']
            or any(not go2[k] or go2[k] != spine[k]
                   for k in ('IMAGE_ID', 'RID', 'MRI_STUDY_DATE', 'LONI_SERIES', 'MODALITY'))
            or any(go2[k] and spine[k] and go2[k] != spine[k] for k in ('LONI_STUDY', 'SERIES_NUMBER'))):
        raise ValueError('Mayo QC, MRIQC and BOLD acquisition identities disagree.')
    direction = qc.text(row.get('fMRI_phase_direction')).upper()
    if direction not in ('AP', 'PA'):
        raise ValueError('Mayo QC direction is missing or indeterminate.')
    return dict(mayo_row=number, mriqc_row=spine['SOURCE_ROW'], mayo_direction=direction,
                direction=phase_axis(nifti, meta, direction, check_axis=not comparing))


def direction_rows(proof, ids):
    record = proof['inputs'].get('verification')
    if record:
        data = json.loads(Path(record['path']).read_text())
        phase = data['phase']
        if data.get('version') == 2:
            tables = {iid: data['sources'][iid]['phase_sources'] for iid in ids
                      if data['sources'][iid]['phase_sources']}
        else:
            tables = data['phase_sources'] if phase else {}
        return (tables, {},
                defaultdict(list, phase.get('GO2_QC', {})), defaultdict(list, phase.get('MRIQC', {})))
    records = [item for name, item in proof['inputs'].items() if name.startswith('record_sub-')]
    if records:
        # Direct Step 4B pins each participant record instead of a cohort-wide
        # verification file. Use the same source rows as a Step 4A binding.
        tables, mayo, mriqc = {}, defaultdict(list), defaultdict(list)
        for item in records:
            path = Path(item['path'])
            if sha(path) != item['sha256']:
                raise ValueError(f'Step 3 participant record changed: {path}')
            selection = json.loads(path.read_text())['selection']
            if not selection:
                continue
            phase = selection['phase']
            for iid in ids & {row['IMAGE_ID'] for row in selection['ages']}:
                if phase:
                    source = selection['sources'][iid] if selection.get('version') == 2 else selection
                    tables[iid] = source['phase_sources']
                mayo[iid].extend(phase.get('GO2_QC', {}).get(iid, []))
                mriqc[iid].extend(phase.get('MRIQC', {}).get(iid, []))
        return tables, {}, mayo, mriqc
    tables = source_tables(proof)
    hashes = {table['path']: table['sha256'] for table in tables.values()}
    if not tables or any(not Path(path).is_file() for path in hashes):
        return {}, {}, {}, {}
    unchanged(hashes)
    mayo = selected_source_rows(tables['GO2_QC']['path'], 'loni_image', ids)
    mriqc = selected_source_rows(tables['MRIQC']['path'], 'image_id', ids)
    unchanged(hashes)
    return tables, hashes, mayo, mriqc


def compare_directions(plans, proof, repairs):
    """Compare the bound BOLD JSON with an independently mapped Mayo direction, once per pair."""
    tables, _, mayo, mriqc = direction_rows(proof, {p['epi_image_id'] for p in plans})
    checks = {}
    for plan in plans:
        epi, iid = plan['epi'], plan['epi_image_id']
        raw = Path(epi['BIDS_JSON_PATH']).read_bytes()
        if sha256(raw).hexdigest() != epi['JSON_SHA256']:
            raise ValueError(f'BOLD JSON changed after binding for I{iid}.')
        meta = json.loads(raw)
        observed = meta.get('PhaseEncodingDirection')
        repaired = repairs.get((epi['BIDS_ROOT'], iid))
        result = dict(phase_qc_status='not_comparable', phase_json_direction='' if repaired else observed,
                      phase_mayo_direction='', phase_expected_direction='', phase_mayo_row='', phase_mriqc_row='',
                      phase_qc_reason='No Step 1 Mayo GO/2 direction source.')
        key = ('sub-' + plan['subject'], 'ses-' + plan['session'])
        if key in checks:
            raise ValueError('Multiple bound BOLD acquisitions for the same QC session.')
        checks[key] = (iid, plan['t1_image_id'], result)
        if not tables:
            continue
        if not mayo[iid]:
            result['phase_qc_reason'] = 'No Mayo GO/2 direction row for this Image ID.'
            continue
        nifti = Path(epi['BIDS_NIFTI_PATH'])
        if sha(nifti) != epi['NIFTI_SHA256']:
            raise ValueError(f'BOLD NIfTI changed after binding for I{iid}.')
        record = dict(SOURCE_IMAGE_ID=iid, SOURCE_PTID=plan['ptid'], STUDY_DATE=plan['date'],
                      SERIES_UID=epi['SERIES_UID'])
        try:
            # External sidecars can omit ImageID. Binding also verifies the UID and declared IDs.
            meta['ImageID'] = qc.integer_id(meta.get('ImageID', iid), 'I')
            resolved = resolve_direction(nifti, meta, record, mayo[iid], mriqc[iid], comparing=True)
        except (KeyError, ValueError, nib.filebasedimages.ImageFileError) as exc:
            result['phase_qc_reason'] = str(exc)
            continue
        expected = resolved['direction']
        result.update(phase_mayo_direction=resolved['mayo_direction'], phase_expected_direction=expected,
                      phase_mayo_row=resolved['mayo_row'], phase_mriqc_row=resolved['mriqc_row'])
        if repaired:
            if observed != expected or any(repaired[k] != value for k, value in resolved.items()):
                raise ValueError(f'BOLD direction differs from the recorded Mayo repair for I{iid}.')
            result.update(phase_qc_status='restored', phase_qc_reason='Original JSON lacked a direction. Restored from Mayo QC.')
        elif observed not in ('i', 'i-', 'j', 'j-', 'k', 'k-'):
            result['phase_qc_reason'] = 'Original BOLD JSON lacks a valid PhaseEncodingDirection.'
        elif observed == expected:
            result.update(phase_qc_status='match', phase_qc_reason='Original JSON agrees with Mayo QC.')
        else:
            result.update(phase_qc_status='mismatch',
                          phase_qc_reason=f"JSON PhaseEncodingDirection {observed} differs from Mayo {resolved['mayo_direction']} ({expected}).")
    return checks
