"""Restore missing BOLD phase-encoding polarity from the Step 1 Mayo QC sources."""
from collections import defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path

import nibabel as nib
import numpy as np

from _shared import sha, unchanged
from s3a_source_qc import qc_registry as qc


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


def phase_axis(nifti, meta, direction):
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
    if (image.header.get_dim_info()[1] not in (None, axis)
            or meta.get('PhaseEncodingAxis') not in (None, name)):
        raise ValueError('Mayo direction conflicts with the phase-encoding axis.')
    endpoint = {'AP': 'P', 'PA': 'A'}[direction]
    return name if orientation[axis] == endpoint else name + '-'


def resolve_direction(nifti, meta, record, mayo, mriqc):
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
                direction=phase_axis(nifti, meta, direction))


def phase_repairs(dataset, evidence, proof, records, *, recorded=None, timing=None):
    """Apply or replay the single-field repair before the optional NFQ timing repair."""
    candidates = {}
    for record in records:
        iid = record['SOURCE_IMAGE_ID']
        if record['MODALITY'] != 'EPI' or (recorded is not None and iid not in recorded['repairs']):
            continue
        nifti = dataset / record['BIDS_NIFTI']
        sidecar = nifti.with_suffix('').with_suffix('.json')
        backup = evidence / 'series' / f'I{iid}.before-phase-encoding.json'
        source = backup if recorded is not None else sidecar
        if not source.resolve().is_relative_to(dataset) or source.resolve() != source:
            raise ValueError('Redirected phase-encoding sidecar.')
        raw = source.read_bytes()
        meta = json.loads(raw)
        if meta.get('PhaseEncodingDirection') in (None, ''):
            candidates[iid] = (record, nifti, sidecar, backup, raw, meta)
    if not candidates and recorded is None:
        return None
    tables = source_tables(proof)
    if not tables:
        if recorded is not None:
            raise ValueError('Recorded phase-encoding repair has no Step 1 Mayo QC source.')
        return None
    hashes = {table['path']: table['sha256'] for table in tables.values()}
    if recorded is None and any(not Path(path).is_file() for path in hashes):
        return dict(sources=tables, repairs={}, unresolved={iid: 'Step 1 QC table unavailable.' for iid in candidates})
    unchanged(hashes)
    mayo = selected_source_rows(tables['GO2_QC']['path'], 'loni_image', candidates)
    mriqc = selected_source_rows(tables['MRIQC']['path'], 'image_id', candidates)
    repairs, unresolved = {}, {}
    for iid, (record, nifti, sidecar, backup, raw, meta) in candidates.items():
        try:
            repair = resolve_direction(nifti, meta, record, mayo[iid], mriqc[iid])
        except (KeyError, ValueError, nib.filebasedimages.ImageFileError) as exc:
            if recorded is not None:
                raise ValueError(f'Cannot replay phase-encoding repair for I{iid}: {exc}') from exc
            unresolved[iid] = str(exc)
            continue
        updated = {**meta, 'PhaseEncodingDirection': repair['direction']}
        before = sha256(raw).hexdigest()
        if recorded is None:
            if before != record['CONVERTED_JSON_SHA256']:
                raise ValueError('BOLD sidecar changed before phase-encoding repair.')
            sidecar.rename(backup)
            sidecar.write_text(json.dumps(updated, indent=2, allow_nan=False) + '\n')
            after = sha(sidecar)
            record['CONVERTED_JSON_SHA256'] = after
        else:
            target = evidence / 'series' / f'I{iid}.before-timing.json' if iid in (timing or {}).get('repairs', {}) else sidecar
            after = sha(target)
            if json.loads(target.read_text()) != updated:
                raise ValueError('BOLD sidecar differs from the verified Mayo phase-encoding repair.')
        repairs[iid] = {**repair, 'original_json_sha256': before, 'repaired_json_sha256': after}
    unchanged(hashes)
    if recorded is not None and (tables != recorded['sources'] or repairs != recorded['repairs']):
        raise ValueError('Mayo phase-encoding repair evidence changed.')
    return dict(sources=tables, repairs=repairs, unresolved=unresolved)
