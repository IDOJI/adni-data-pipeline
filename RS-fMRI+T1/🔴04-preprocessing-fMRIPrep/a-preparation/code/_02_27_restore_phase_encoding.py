"""Restore missing polarity in a Step 4A working copy using verified Mayo evidence."""
from hashlib import sha256
import json
from pathlib import Path

import nibabel as nib

from support.pipeline._shared import sha, unchanged
from support.pipeline._phase_evidence import (
    compare_directions, phase_axis, resolve_direction, selected_source_rows, source_tables,
)


def verify_mayo_source(path, proof):
    tables = source_tables(proof)
    path = Path(path).expanduser().resolve()
    if not tables or not path.is_file() or str(path) != tables['GO2_QC']['path']:
        raise ValueError('--mayo-qc requires the Mayo GO/2 QC table recorded by Step 1.')
    unchanged({path: tables['GO2_QC']['sha256']})


def phase_repairs(dataset, evidence, proof, records, *, recorded=None, timing=None, images_root=None):
    """Apply or replay the single-field repair before the optional NFQ timing repair."""
    candidates = {}
    for record in records:
        iid = record['SOURCE_IMAGE_ID']
        if record['MODALITY'] != 'EPI' or (recorded is not None and iid not in recorded['repairs']):
            continue
        nifti = (images_root or dataset) / record['BIDS_NIFTI']
        sidecar = (dataset / record['BIDS_NIFTI']).with_suffix('').with_suffix('.json')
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
            backup.parent.mkdir(parents=True, exist_ok=True)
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
