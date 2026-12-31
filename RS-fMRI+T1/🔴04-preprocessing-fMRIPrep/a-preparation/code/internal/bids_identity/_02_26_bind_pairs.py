"""Verify Step 1 image pairs and their prepared metadata against the original BIDS dataset."""
from importlib import import_module
from contextlib import ExitStack
import sys
from pathlib import Path
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

legacy = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code.internal.bids_identity._02_20_bind_images')
from support.pipeline import _bound_plans
from support.pipeline._bound_plans import (VERSION, NAMES, SELECTION_VERSION, _check_pair, bind,
                                           identity_fields, iid, inspect_file, inspect_header, load_expected,
                                           pair_session_id, path_within, proof_files, read_csv, read_json,
                                           resident, scanner, sha, true, verified_plans, verify_plan)

write_csv = legacy.write_csv


def pair_source(row, observation):
    """Keep the acquisition audit and select the physical file in this pair's session."""
    return {**row, **{out: observation[key] for out, key in [
        ('BIDS_ROOT', 'BIDS_ROOT'), ('BIDS_NIFTI_PATH', 'NIFTI_PATH'), ('BIDS_JSON_PATH', 'JSON_PATH'),
        ('SUBJECT', 'SUBJECT'), ('SESSION', 'SESSION'), ('NIFTI_SHA256', 'NIFTI_SHA256'),
        ('JSON_SHA256', 'JSON_SHA256')]}}


def _verify_shared_t1(row, copies, mapping):
    """Accept different session links only when all other T1w metadata and image bytes agree."""
    if len({copy['NIFTI_SHA256'] for copy in copies}) != 1:
        return
    reference = None
    for copy in copies:
        if copy['STATUS'] != 'verified':
            return
        meta = read_json(copy['JSON_PATH'])
        epi = meta.pop('MatchedFMRIImageID', None)
        pair = mapping.get(epi) if isinstance(epi, str) else None
        if (not pair or pair['t1_image_id'] != 'I' + row['IMAGE_ID']
                or pair['bids_session_id'] != 'ses-' + copy['SESSION']
                or pair['bids_subject_id'] != 'sub-' + copy['SUBJECT']):
            return
        fields = json.dumps(meta, sort_keys=True, allow_nan=False)
        if reference is not None and reference != fields:
            return
        reference = fields
    row.update(pair_source(row, copies[0]), BIDS_STATUS='verified', REASON='equivalent_verified_copies')
    row.update({field: copies[0][field] for field in scanner.FIELDS})


def described_root(root):
    """Accept rootless imports only when each participant has a verified description."""
    from support.pipeline._participant_metadata import (mapping_files, read_participant, read_subject,
                                                       step3_record_path, step3_selection)

    root = Path(root).resolve()
    description = root / 'dataset_description.json'
    if resident(description):
        return True
    if description.is_symlink() or description.exists():
        return False
    paths = mapping_files(root)
    if not paths or {path.parent for path in paths} != set(root.glob('sub-*')):
        return False
    for path in paths:
        if not resident(path):
            return False
        mapping = read_participant(path)
        if 'mapping_version' in mapping:
            continue
        source = step3_record_path(path, mapping)
        if not source or not resident(source):
            return False
        record = read_subject(path.parent, 'Step03', mapping['SubjectID'])
        if 'dataset_description' not in record:
            return False
        step3_selection(record, mapping, sha(path))
    return True


def bind_pairs(proof, images, epis, roots, expected, *, prepared=None, progress=None):
    from support.pipeline import _scan_contract as _convert_dicom
    EVIDENCE = _convert_dicom.EVIDENCE
    pair_mapping = _convert_dicom.pair_mapping
    pair_stem = _convert_dicom.pair_stem

    selected = [r for r in images if true(r['PAIR_SELECTED'])]
    mapping = {p['epi_image_id'][1:]: p for p in pair_mapping(proof, selected)}
    # Check every observed copy, including duplicate T1s reused across sessions.
    inputs = proof.get('inputs', {})
    participant_only = ('verification' in inputs and 'description' not in inputs
                        and any(name.startswith('record_sub-') for name in inputs))
    # Recognize embedded descriptions at intake, keeping the receipt validator
    # unchanged so earlier binding receipts remain verifiable.
    if not participant_only:
        roots = [root for root in roots if described_root(root)]
        participant_only = any(not resident(Path(root) / 'dataset_description.json') for root in roots)
    image_rows, files, _, _ = legacy.bind(images, [], roots, expected, prepared=prepared,
                                           participant_only=participant_only)
    by_id = {r['IMAGE_ID']: r for r in images}
    copies = defaultdict(list)
    for file in files:
        copies[file['IMAGE_ID']].append(file)
    for row in image_rows:
        if row['MODALITY'] == 'T1' and row['BIDS_STATUS'] == 'conflict':
            _verify_shared_t1(row, copies[row['IMAGE_ID']], mapping)
    verified = {r['IMAGE_ID']: r for r in image_rows if r['BIDS_STATUS'] == 'verified'}
    paired = any(r['SESSION'].startswith('EPII') for r in files)
    for root in roots:
        record = Path(root) / EVIDENCE / 'conversion.json'
        if record.is_file() and read_json(record).get('session_scheme') == 'image_ids':
            paired = True
    sessions = defaultdict(lambda: defaultdict(list))
    for r in files:
        sessions[r['SUBJECT'], r['SESSION']][r['BIDS_ROOT']].append(r)

    def acquisitions(pair):
        ids = [pair['epi_image_id'][1:], pair['t1_image_id'][1:]]
        rows = [verified.get(iid) for iid in ids]
        if not paired or not all(rows):
            return rows
        key = pair['bids_subject_id'][4:], pair['bids_session_id'][4:]
        stems = [pair_stem(pair, modality) for modality in ('EPI', 'T1')]
        for root, copies in sessions[key].items():
            paths = {Path(r['SOURCE_JSON_PATH']).relative_to(root): r for r in copies}
            sidecars = [stem.with_suffix('.json') for stem in stems]
            if set(paths) != set(sidecars):
                continue
            exact = [paths[path] for path in sidecars]
            if all(r['IMAGE_ID'] == iid and r['STATUS'] == 'verified' for r, iid in zip(exact, ids)):
                bold, t1 = [read_json(copy['JSON_PATH']) for copy in exact]
                if 'MatchedT1ImageID' in bold or 'MatchedFMRIImageID' in t1:
                    if (bold.get('MatchedT1ImageID'), t1.get('MatchedFMRIImageID')) != (ids[1], ids[0]):
                        continue
                return [pair_source(row, copy) for row, copy in zip(rows, exact)]
        return None, None

    linked, plans = [], []
    seen_epi, seen_keys = set(), set()
    if progress and epis:
        progress(0, len(epis))
    for epi in epis:
        key, eid = epi['EPI_KEY'], epi['EPI_IMAGE_ID']
        # A held EPI has a decision row but no acquisition in the Step 3 dataset.
        held = 'verification' in proof.get('inputs', {}) and eid not in mapping
        if eid in seen_epi or key in seen_keys or (eid not in by_id and not held):
            raise ValueError('EPI manifest/source identity conflict')
        seen_epi.add(eid)
        seen_keys.add(key)
        pair = mapping.get(eid)
        reasons, states = [], {}
        e = t = None
        if pair is None:
            reasons.append('not_selected_in_stage_1')
        else:
            tid = pair['t1_image_id'][1:]
            status = 'same_day_proposed' if pair['epi_date'] == pair['t1_date'] else 'cross_date_proposed'
            if ((epi['PTID'], epi['MRI_STUDY_DATE'], epi['PROPOSED_T1_IMAGE_ID'], epi['PROPOSED_T1_DATE']) !=
                    (pair['subject_id'], pair['epi_date'], tid, pair['t1_date']) or epi['T1_PAIRING_STATUS'] != status
                    or str(epi['SIGNED_T1_MINUS_EPI_DAYS']) != pair['interval_days']
                    or epi['EPI_SERIES_UID'] != by_id[eid]['SERIES_UID']):
                raise ValueError('Authenticated Stage 1 pairing and mapping disagree')
            if (true(epi['PAIRING_REVIEW_REQUIRED']) or epi['EPI_METADATA_QC_STATE'] != 'documented'
                    or epi['PROTOCOL_SCOPE'] != 'GO_2_3'):
                reasons.append('source_pairing_review_pending')
            for modality, iid in [('EPI', eid), ('T1', tid)]:
                r = by_id[iid]
                if (not true(r['ELIGIBLE']) or r['QC_STATUS'] != 'pass' or r['EXCLUSION_REASONS']
                        or r['SOURCE_QC_STATUS'] != 'pass' or r['DOWNLOAD_TIER'] != 'source_qc_pass'):
                    reasons.append(modality + '_source_QC_pending_or_blocked')
            e, t = acquisitions(pair)
            if not e or not t:
                reasons.append('exact_pair_BIDS_identity_pending')
            else:
                for field in scanner.FIELDS:
                    states[field] = scanner.comparison(e, t, field)
                    values = {scanner.normalized(field, r.get(field)) for r in (e, t, by_id[eid], by_id[tid])} - {''}
                    if len(values) > 1:
                        reasons.append('pair_scanner_mismatch:' + field)
                    elif states[field] == 'unknown' and field in {'MANUFACTURER', 'FIELD_STRENGTH'}:
                        reasons.append('pair_scanner_unverified:' + field)
        linked.append({**epi, 'VERIFIED_BIDS_BOLD_PATH': e['BIDS_NIFTI_PATH'] if e else '',
                       'VERIFIED_BIDS_T1_PATH': t['BIDS_NIFTI_PATH'] if t else '',
                       'BIDS_IDENTITY_STATUS': 'verified' if e and t else 'pending',
                       'PHYSICAL_SCANNER_COMPARISON': ';'.join(k + ':' + v for k, v in states.items()),
                       'PREPROCESSING_READY': not reasons, 'ANALYSIS_READY': False,
                       'READINESS_BLOCKERS': ';'.join(reasons) or 'postprocessing_and_scientific_QC_pending'})
        if not reasons:
            plans.append(dict(epi_key=key, ptid=pair['subject_id'], date=pair['epi_date'], t1_date=pair['t1_date'],
                              epi_image_id=eid, t1_image_id=tid, phase=by_id[eid]['SEARCH_PHASE'].replace(' ', ''),
                              subject=pair['bids_subject_id'][4:], session=pair['bids_session_id'][4:],
                              session_scheme='image_ids', epi=e, t1=t, preprocessing_ready=True, analysis_ready=False))
        if progress:
            progress(len(linked), len(epis))
    if not set(mapping) <= seen_epi:
        raise ValueError('Mapped EPI missing from Stage 1 manifest')
    return image_rows, files, linked, plans


def run(config, *, progress=None):
    with ExitStack() as rollback:
        summary = _run(config, rollback, progress=progress)
        rollback.pop_all()
        return summary


def _run(config, rollback, *, progress=None):
    cfg = read_json(config)
    if read_json(cfg['pairing_receipt']).get('kind') != SELECTION_VERSION:
        return legacy.run(config)
    out = Path(cfg['output_dir'])
    prefix = cfg.get('prefix', '')
    inputs = {k: Path(cfg[k]).resolve() for k in ('images', 'epi_manifest', 'pairing_receipt')}
    inputs['config'] = Path(config).resolve()
    inputs.update({f'hash_evidence_{i}': Path(p).resolve() for i, p in enumerate(cfg['hash_evidence'])})
    from support.pipeline import _scan_contract as _convert_dicom
    EVIDENCE = _convert_dicom.EVIDENCE
    metadata = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code.internal.metadata._02_29_prepare_metadata')
    prior = proof_files(inputs['pairing_receipt'])
    prepared = {}
    if cfg.get('prepare_metadata') and len(cfg['bids_roots']) != 1:
        raise ValueError('Prepare one recorded Step 3 dataset at a time.')
    for i, root in enumerate(cfg['bids_roots']):
        dataset = Path(root).resolve()
        record = dataset / EVIDENCE / 'conversion.json'
        conversion = metadata.conversion_record(dataset, proof=prior)
        if conversion.get('session_scheme') != 'image_ids':
            continue
        replayed = {}
        hashes = metadata.verify_conversion(dataset, inputs['pairing_receipt'], replayed=replayed)
        if isinstance(hashes, list):
            if set(hashes) != {Path(p).resolve() for p in cfg['hash_evidence']}:
                raise ValueError('Use all participant records from the selected BIDS dataset.')
        elif hashes not in inputs.values():
            raise ValueError('Include the recorded conversion hashes for paired BIDS.')
        if not isinstance(hashes, list):
            inputs[f'conversion_{i}'] = record
            inputs[f'conversion_audit_{i}'] = record.parent / 'conversion-audit.tsv'
        for sub in conversion.get('participant_hashes', {}):
            inputs[f'participant_{i}_{sub}'] = dataset / 'sourcedata' / f'{sub}.json'
        if cfg.get('prepare_metadata'):
            prepared, sources = metadata.prepare_metadata(dataset, prior, hashes, out, rollback=rollback,
                                                          replayed=replayed)
            inputs.update(sources)
        timing = conversion.get('philips_nfq')
        if timing and timing.get('path'):
            inputs[f'philips_nfq_{i}'] = Path(timing['path'])
            for iid in timing['repairs']:
                inputs[f'philips_original_{i}_{iid}'] = record.parent / 'series' / f'I{iid}.before-timing.json'
    if cfg.get('prepare_metadata') and 'preparation_0' not in inputs:
        raise ValueError('Missing paired Step 3 conversion evidence.')
    before = {k: sha(p) for k, p in inputs.items()}
    for k, field in [('images', 'candidates'), ('epi_manifest', 'epi')]:
        if before[k] != prior['outputs'][field]['sha256']:
            raise ValueError('Binding input differs from the Stage 1 receipt: ' + k)
    targets = {k: out / (prefix + n) for k, n in NAMES.items()}
    if any(p.exists() for p in targets.values()):
        raise FileExistsError('Use a new binding output directory/prefix')
    result = bind_pairs(prior, read_csv(inputs['images']), read_csv(inputs['epi_manifest']), cfg['bids_roots'],
                        load_expected(cfg['hash_evidence']), prepared=prepared, progress=progress)
    image_rows, files, linked, plans = result
    if not linked:
        raise ValueError('Empty EPI population')
    if before != {k: sha(p) for k, p in inputs.items()}:
        raise ValueError('Input changed during verification')
    # Recheck current file snapshots, not just a saved historical validator result.
    for row in files:
        if row['STATUS'] == 'verified' and (sha(row['NIFTI_PATH']) != row['NIFTI_SHA256'] or sha(row['JSON_PATH']) != row['JSON_SHA256']):
            raise ValueError('BIDS file changed during verification')
    summary = {'version': VERSION, 'source_images': len(image_rows), 'retained_epi': len(linked),
               'file_observations': len(files), 'file_status': dict(Counter(r['STATUS'] for r in files)),
               'image_status': dict(Counter(r['BIDS_STATUS'] for r in image_rows)),
               'preprocessing_ready': len(plans), 'held_epi': len(linked) - len(plans),
               'analysis_ready': 0, 'scope': 'identity/hash/header validation; no imaging quality approval or compute launch'}
    out.mkdir(parents=True, exist_ok=True)
    published = []
    try:
        for k, rows in [('images', image_rows), ('files', files), ('epi', linked)]:
            fields = list(rows[0]) if rows else ['STATUS', 'REASON']
            legacy.write_csv(targets[k], rows, fields)
            published.append(targets[k])
        for k, value in [('plans', plans), ('summary', summary)]:
            with targets[k].open('x') as f:
                json.dump(value, f, ensure_ascii=False, indent=2)
            published.append(targets[k])
        receipt = {'version': VERSION, 'created_utc': datetime.now(timezone.utc).isoformat(),
                   'inputs': {k: {'path': str(p), 'sha256': before[k]} for k, p in inputs.items()},
                   'outputs': {k: {'path': str(p.resolve()), 'sha256': sha(p)} for k, p in targets.items() if k != 'receipt'},
                   **_bound_plans.validation_sources(__file__, legacy.__file__)}
        with targets['receipt'].open('x') as f:
            json.dump(receipt, f, ensure_ascii=False, indent=2)
        published.append(targets['receipt'])
    except Exception:
        for p in published:
            p.unlink()
        raise
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    print(json.dumps(run(parser.parse_args().config), indent=2))


if __name__ == '__main__':
    main()
