"""Verify Step 1 NFQ evidence and restore missing Philips SliceTiming in the Step 4A copy."""
from collections import Counter, defaultdict
from hashlib import sha256
from importlib import import_module
import csv
import json
import math
from pathlib import Path

import nibabel as nib
import numpy as np

from support.pipeline._shared import read, sha, unchanged

qc = import_module('🔴01-selection.code.source_qc._01_02_qc_registry')
nfq = import_module('🔴01-selection.code.source_qc._01_03_nfq_quality')
timing = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code._02_04_insert_philips_slicetiming')
binding = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code.bids_identity._02_26_bind_pairs')

UID_FIELDS = ('SeriesInstanceUID', 'SERIESINSTANCEUID', 'SERIES_UID')
DATE_FIELDS = ('StudyDate', 'STUDYDATE', 'SERIESDATE', 'SCANDATE', 'MRI_STUDY_DATE', 'Scan_Date')


def _sources(proof, requested):
    receipt = proof['inputs'].get('source_qc_receipt')
    if not receipt:
        if requested:
            raise ValueError('Philips timing requires a Step 1 QC input.')
        return {}, None, None, {}
    path = Path(receipt['path'])
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != receipt['sha256']:
        raise ValueError('Step 1 QC receipt changed.')
    artifact = json.loads(raw)
    if artifact['kind'] != 'source_qc_v1':
        raise ValueError('Unexpected Step 1 QC receipt.')
    inputs = dict(artifact['inputs_sha256'])
    outputs = artifact.get('outputs_sha256', {})
    registry = path.with_name('qc_registry_summary.json')
    audit = path.with_name('nfq_raw_audit.tsv')
    hashes = {path: receipt['sha256']}
    for table in (registry, audit, path.with_name('image_qc.tsv')):
        if table.name in outputs:
            hashes[table] = outputs[table.name]
    unchanged(hashes)

    # Step 1 records the non-NFQ inputs by role. The remaining pinned paths
    # are the NFQ exports, regardless of their filenames or argument order.
    mriqc = None
    if registry in hashes:
        sources = binding.read_json(registry)['sources']
        for role, source in sources.items():
            name = str(Path(source['path']).resolve())
            if inputs.pop(name, None) != source['sha256']:
                raise ValueError(f'{role} differs from the Step 1 QC input.')
            if role == 'MRIQC':
                mriqc = name
                hashes[name] = source['sha256']
    elif len(inputs) != 1:
        # Older receipts can identify one explicitly pinned UID table only.
        inputs = {}
    if requested and requested not in inputs:
        raise ValueError('Philips timing table differs from the Step 1 QC input.')
    return inputs, mriqc, audit if audit in hashes else None, hashes


def verify_nfq_source(path, proof):
    path = str(Path(path).expanduser().resolve())
    inputs, _, _, _ = _sources(proof, path)
    unchanged({path: inputs[path]})


def _audit_groups(rows):
    # Step 1 binds source labels and paths separately. Replay every export
    # as a whole so a row number in another file cannot establish identity.
    groups = defaultdict(list)
    for row in rows:
        groups[row['NFQ_SOURCE']].append(tuple(sorted((k, str(v)) for k, v in row.items() if k != 'NFQ_SOURCE')))
    return Counter(tuple(group) for group in groups.values())


def _index(paths, mriqc, audit, records):
    for path in (*paths, mriqc):
        if not path:
            continue
        with Path(path).open(newline='', encoding='utf-8-sig') as stream:
            fields = next(csv.reader(stream), [])
        if len(set(fields)) != len(fields):
            raise ValueError('Duplicate columns in Step 1 timing source.')
    raw = {path: qc.read_source(path)[0] for path in paths}
    candidates = defaultdict(dict)
    spine, holds = {}, {}
    if mriqc:
        registry = [row for _, row in qc.read_source(mriqc)[0]]
        spine, evidence, holds, replay = nfq.map_raw_nfq(registry, raw)
        if audit and _audit_groups(read(audit)) != _audit_groups(replay):
            raise ValueError('Step 1 NFQ raw audit differs from the source tables.')
        if audit:
            for iid, matches in evidence.items():
                for match in matches:
                    candidates[iid][match['source'], match['row']] = match['method']

    by_uid = defaultdict(set)
    for record in records:
        if record['MODALITY'] == 'EPI':
            by_uid[record['SERIES_UID']].add(record['SOURCE_IMAGE_ID'])
    for ids in by_uid.values():
        if len(ids) > 1:
            for iid in ids:
                holds[iid] = ['Duplicate BOLD series UID.']
    rows = {}
    for path, table in raw.items():
        for number, row in table:
            key = path, number
            rows[key] = row
            for field in UID_FIELDS:
                uid = qc.text(row.get(field))
                for iid in by_uid.get(uid, ()):
                    candidates[iid][key] = 'series-uid'
    return spine, candidates, holds, rows


def _match(record, meta, index):
    spine, candidates, holds, rows = index
    iid, uid = record['SOURCE_IMAGE_ID'], record['SERIES_UID']
    ptid, day = record['SOURCE_PTID'], record['STUDY_DATE']
    rid = qc.integer_id(ptid.split('_')[-1])
    dates = ('StudyDate', 'SeriesDate', 'AcquisitionDate', 'AcquisitionDateTime')
    if (not uid or meta.get('SeriesInstanceUID') != uid or meta.get('ImageID') != iid
            or timing.identity_value(meta, UID_FIELDS) != uid
            or timing.identity_value(meta, dates, date=True) not in ('', day)):
        raise ValueError('Philips sidecar identity is missing or differs from the mapped scan.')
    if holds.get(iid):
        raise ValueError('Ambiguous or conflicting Step 1 NFQ match.')
    if len(candidates[iid]) != 1:
        raise ValueError('No unique NFQ timing row for the mapped scan.')
    (path, number), method = next(iter(candidates[iid].items()))
    row = rows[path, number]
    series_uid = timing.identity_value(row, UID_FIELDS)
    if ('philips' not in qc.text(row.get('MANUFACTURER')).lower()
            or qc.integer_id(row.get('RID')) != rid
            or timing.identity_value(row, ('ParticipantID', 'PTID')) not in ('', ptid)
            or any(qc.integer_id(row.get(k), 'I') not in ('', iid) for k in ('LONIImage', 'LONI_IMAGE', 'IMAGE_ID'))
            or timing.identity_value(row, DATE_FIELDS, date=True) != day
            or series_uid not in ('', uid)):
        raise ValueError('NFQ and BOLD acquisition identities disagree.')

    series = qc.integer_id(timing.identity_value(row, ('SeriesNumber', 'SERIESNUMBER')))
    sidecar_number = qc.integer_id(meta.get('SeriesNumber'))
    item = spine.get(iid)
    if spine and (not item or not item['is_epi'] or item['ptid'] != ptid or item['date'] != day or item['uid'] != uid):
        raise ValueError('MRIQC and BOLD acquisition identities disagree.')
    if len({series, sidecar_number, item['number'] if item else ''} - {''}) > 1:
        raise ValueError('NFQ and BOLD series numbers disagree.')
    clock = timing.identity_value(row, ('SeriesTime', 'SERIESTIME'))
    seconds = nfq.seconds(clock)
    if clock and item and (seconds is None or item['time'] is None or abs(seconds - item['time']) > 1):
        raise ValueError('NFQ and MRIQC series times disagree.')
    if meta.get('SeriesTime') and clock:
        sidecar_time = nfq.seconds(meta['SeriesTime'])
        if seconds is None or sidecar_time is None or abs(seconds - sidecar_time) > 1:
            raise ValueError('NFQ and BOLD series times disagree.')
    if not series_uid and (method != 'rid-date-series-number-time' or not series or seconds is None):
        raise ValueError('No verified Step 1 composite match for the NFQ timing row.')
    return row, path, number, method


def _slice_times(nifti, meta, row, *, legacy):
    tr = float(row.get('REPETITIONTIME') or 'nan') / 1000
    tolerance = 0.1 if legacy else 1e-5
    if not math.isfinite(tr) or tr <= 0 or abs(tr - meta['RepetitionTime']) > tolerance:
        raise ValueError('Philips NFQ and BOLD repetition times disagree.')
    raw = qc.text(row.get('SLICETIMING')).removesuffix('_')
    if any(not value for value in raw.split('_')):
        raise ValueError('Missing NFQ slice timing value.')
    values = timing.parse_abs_slice_timing(raw)
    if max(values) >= tr:
        raise ValueError('SliceTiming outside NFQ repetition time.')
    # A missing polarity blocks readiness but does not invalidate independent slice evidence.
    binding.inspect_header(nifti, {**meta, 'SliceTiming': values}, 'EPI', require_phase=legacy)
    image = nib.load(nifti)
    direction = binding.scanner.slice_direction(image.header, meta, require_phase=legacy)
    axis = 'ijk'.index(direction[0])
    forms = [affine for affine, code in (image.get_qform(coded=True), image.get_sform(coded=True)) if code]
    if not forms or any(not np.isfinite(affine).all() for affine in forms):
        raise ValueError('Missing or invalid NIfTI spatial orientation.')
    codes = {nib.aff2axcodes(affine)[axis] for affine in forms}
    if (len(codes) != 1 or not codes <= {'I', 'S'}
            or any(abs(a[2, axis]) <= max(abs(a[:2, axis])) for a in forms)):
        raise ValueError('Unverified inferior-to-superior slice orientation.')
    # NFQ is inferior-to-superior. A negative BIDS direction lists the
    # highest voxel index first, independently of the affine's polarity.
    reverse = ('I' in codes) != direction.endswith('-')
    return values[::-1] if reverse else values


def philips_repairs(dataset, proof, records, nfq_path, *, recorded=None, images_root=None):
    """Repair a staged BIDS tree, or replay a recorded repair without writing."""
    direct = import_module('🔴03-bids.code._02_03_convert_dicom')
    dataset = Path(dataset).resolve()
    images_root = Path(images_root or dataset).resolve()
    if proof.get('kind') != binding.SELECTION_VERSION:
        raise ValueError('Philips timing repair requires a paired Step 1 selection.')
    selected = direct.selected_rows(proof)
    pairs = {p['epi_image_id'][1:]: p for p in direct.pair_mapping(proof, selected)}
    uids = {r['IMAGE_ID']: r['SERIES_UID'] for r in selected}
    legacy = recorded is not None and 'unresolved' not in recorded
    pending = {}
    for record in records:
        if record['MODALITY'] != 'EPI':
            continue
        iid = record['SOURCE_IMAGE_ID']
        entry = recorded['repairs'].get(iid) if recorded is not None else None
        pair = pairs[iid]
        stem = direct.pair_stem(pair, 'EPI')
        if str(stem.with_suffix('.nii.gz')) != record['BIDS_NIFTI']:
            raise ValueError('Philips repair path differs from the selected pair.')
        sidecar = dataset / stem.with_suffix('.json')
        original = dataset / direct.EVIDENCE / 'series' / f'I{iid}.before-timing.json'
        if any(path.resolve() != path for path in (sidecar, original)):
            raise ValueError('Redirected Philips sidecar.')
        if recorded is not None and original.is_file() != (entry is not None):
            raise ValueError('Philips timing backup and recorded repairs disagree.')
        if legacy and entry is None:
            continue
        raw = (original if entry else sidecar).read_bytes()
        before = sha256(raw).hexdigest()
        if before != (entry['original_json_sha256'] if entry else record['CONVERTED_JSON_SHA256']):
            raise ValueError('Original Philips sidecar changed.')
        meta = json.loads(raw)
        if 'philips' not in str(meta.get('Manufacturer', '')).lower() or 'SliceTiming' in meta:
            if entry:
                raise ValueError('Unexpected repair of an existing timing or non-Philips scan.')
            continue
        uid = record['SERIES_UID']
        if (uid != uids[iid] or record['STUDY_DATE'] != pair['epi_date']
                or record['SOURCE_PTID'] != pair['subject_id']):
            raise ValueError('Philips Image ID, date or series UID differs from the mapped scan.')
        pending[iid] = record, sidecar, original, before, meta
    if not pending and not nfq_path and recorded is None:
        return None

    requested = str(Path(nfq_path).expanduser().resolve()) if nfq_path else None
    paths, mriqc, audit, hashes = _sources(proof, requested)
    primary = requested or min(paths, default=None)
    result = dict(path=primary, sha256=paths.get(primary), repairs={})
    if not legacy:
        result['unresolved'] = {}
        if len(paths) > 1:
            result['sources'] = paths
    index = None
    if paths:
        hashes.update(paths)
        available = True
        for path, digest in hashes.items():
            if not Path(path).is_file():
                available = False
            elif sha(path) != digest:
                raise ValueError('Philips timing table differs from the Step 1 QC input.')
        if available:
            index = _index(paths, mriqc, audit, records)
    for iid, (record, sidecar, original, before, meta) in pending.items():
        nifti = images_root / record['BIDS_NIFTI']
        if nifti.resolve() != nifti or sha(nifti) != record['NIFTI_SHA256']:
            raise ValueError('BOLD image changed before Philips timing repair.')
        try:
            if index is None:
                raise ValueError('No available Step 1 NFQ timing source.')
            row, path, number, method = _match(record, meta, index)
            updated = {**meta, 'SliceTiming': _slice_times(nifti, meta, row, legacy=legacy)}
        except (KeyError, TypeError, ValueError, nib.filebasedimages.ImageFileError, nib.spatialimages.HeaderDataError) as exc:
            if recorded is not None and iid in recorded['repairs']:
                raise ValueError(f'Cannot replay Philips timing repair for I{iid}: {exc}') from exc
            result['unresolved'][iid] = str(exc)
            continue
        if recorded is not None:
            if binding.read_json(sidecar) != updated:
                raise ValueError('Philips sidecar differs from the verified NFQ repair.')
        else:
            original.parent.mkdir(parents=True, exist_ok=True)
            if original.exists() or sha(sidecar) != before:
                raise ValueError('Existing Philips backup or changed sidecar.')
            sidecar.rename(original)
            direct.save(sidecar, updated)
        after = sha(sidecar)
        if recorded is None:
            record['CONVERTED_JSON_SHA256'] = after
        repair = dict(original_json_sha256=before, repaired_json_sha256=after, nfq_row=number + 1)
        if not legacy:
            repair.update(nfq_path=path, match_basis=method)
        result['repairs'][iid] = repair
    if index is not None:
        unchanged(hashes)
    if recorded is not None and result != recorded:
        raise ValueError('Philips NFQ input or repair evidence changed.')
    return result
