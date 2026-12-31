"""Join the exact finalized imaging runs to the Step 7 clinical eligibility audit."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import shutil

from support.pipeline._participant_metadata import (MAPPING_IGNORE, is_mapping, mapping_path, session_mapping,
                                                    validate_participant)

from support.pipeline import _xcpd_contract as runs
from support.pipeline._scan_contract import image_id, participant, scan_date
from support.pipeline._shared import read, sha, snapshot, true, unchanged, verify_bundle
from support.start._study import finalized_master


def check(condition, message):
    if not condition:
        raise ValueError(message)


def indexed(path, columns):
    result = {}
    for raw in read(path, (*runs.KEYS, *columns)):
        row = {k: '' if v == 'NA' else v for k, v in raw.items()}
        key = runs.key(row)
        check(key not in result, f'Duplicate run identity in {path.name}')
        result[key] = row
    return result


def eligible_runs(folder, *, events=None):
    """Require a continuous evidence chain from finalization through clinical review."""
    pointer = folder / 'finalization.json'
    check(pointer.is_file(), 'Run Step 7 and finalize imaging QC before exporting.')
    master = finalized_master(folder.parent)
    summary = master.with_name('summary.json')
    included = master.with_name('final_included_runs.tsv')
    clinical = folder / 'clinical'
    inclusion = folder / 'inclusion'
    audit = inclusion / 'inclusion_audit.tsv'
    check(audit.is_file(), 'Run Step 7 clinical review before exporting.')
    evidence = snapshot([pointer, master, summary, included, clinical / 'artifact.json',
                         inclusion / 'artifact.json', audit])
    final = runs.load(summary)
    required = ('ptid', 'pair_id', 'epi_image_id', 'epi_date', 'mt1_image_id', 'mt1_date', 'config_id',
                'final_qc_status', 'final_include', 'xcpd_status', 'functional_outputs_valid', 'xcpd_attempt')
    qc = indexed(master, required)
    counts = Counter(row['final_qc_status'] for row in qc.values())
    check(qc and final['runs'] == len(qc) and final['counts']['final_qc_status'] == dict(counts)
          and counts.keys() <= {'include', 'exclude', 'pending_review', 'processing_failed'}, 'Final QC summary disagrees with the master.')
    approved = {}
    for key, row in qc.items():
        passed = row['final_qc_status'] == 'include'
        check(true(row['final_include']) == passed, 'Conflicting imaging QC decision.')
        if passed:
            check(row['xcpd_status'] == 'success' and true(row['functional_outputs_valid']),
                  'Imaging inclusion requires a successful validated XCP-D run.')
            approved[key] = row
    check(indexed(included, required) == approved, 'Included runs differ from the final QC master.')
    clinical_record = verify_bundle(clinical, 'clinical_validation_v2')
    record = verify_bundle(inclusion, 'final_inclusion_validation_v1')
    check(clinical_record['inputs_sha256'].get(str(included.resolve())) == sha(included)
          and record['inputs_sha256'].get(str((clinical / 'artifact.json').resolve())) == sha(clinical / 'artifact.json')
          and record['outputs_sha256'].get(audit.name) == sha(audit),
          'Clinical eligibility does not belong to the finalized runs.')
    for proof in (clinical_record, record):
        unchanged(proof['inputs_sha256'])
        for path, value in proof['inputs_sha256'].items():
            check(evidence.setdefault(path, value) == value, 'Conflicting clinical review inputs.')
    rows = indexed(audit, ('PTID', 'IMAGE_ID', 'MRI_STUDY_DATE', 'SOURCE_MODALITY', 'CLINICAL_STATUS',
                           'SOURCE_QC_STATUS', 'INCLUSION_STATUS'))
    check(rows.keys() == approved.keys(), 'Clinical audit and imaging inclusion cover different runs.')
    selected = defaultdict(dict)
    seen = set()
    for key, row in rows.items():
        if row['INCLUSION_STATUS'] != 'eligible':
            continue
        q = approved[key]
        iid = image_id(row['IMAGE_ID'])
        check(row['CLINICAL_STATUS'] == row['SOURCE_QC_STATUS'] == 'pass' and row['SOURCE_MODALITY'] == 'EPI'
              and row['config_id'] == q['config_id'] and row['pair_id'] == q['pair_id']
              and participant(row['PTID']) == participant(q['sub']) == q['ptid']
              and iid == image_id(q['epi_image_id']) and scan_date(row['MRI_STUDY_DATE']) == scan_date(q['epi_date'])
              and iid not in seen, 'Inconsistent or ambiguous clinical eligibility for an EPI acquisition.')
        seen.add(iid)
        selected[q['ptid'], q['pair_id']][key] = q
    check(selected, 'No runs passed both final imaging QC and clinical eligibility. Nothing exported.')
    if events is not None:
        events.emit('check', '✓ Final imaging QC and clinical eligibility records verified')
        clinical_counts = Counter(row['INCLUSION_STATUS'] for row in rows.values())
        pending = counts['pending_review'] + clinical_counts['pending'] + clinical_counts['hold']
        if pending:
            events.emit('warning', f'{pending:,} runs pending review or held out of export', count=pending)
        if counts['processing_failed']:
            events.emit('warning', f"{counts['processing_failed']:,} runs failed processing checks",
                        count=counts['processing_failed'])
    return qc, selected, evidence


def export_bids(folder, selected, archived, target, evidence, *, progress=None):
    """Copy exactly the approved Step 3 pairs. Never copy an entire subject directory."""
    if archived is None:
        from support.start._imaging import cohort_inputs

        from support.start._step_paths import processing_study, processing_subjects

        scoped = processing_subjects(processing_study(folder), 'Step04B')
        folders = [scoped[ptid] for ptid in sorted({ptid for ptid, _ in selected})] if scoped else [folder]
        roots, records = set(), {}
        for runtime in folders:
            receipt, plans = cohort_inputs(runtime)
            roots.update(Path(plan[role]['BIDS_ROOT']) for plan in plans for role in ('epi', 't1'))
            for item in runs.load(receipt)['inputs'].values():
                check(records.setdefault(item['path'], item['sha256']) == item['sha256'],
                      'Different hashes for a shared BIDS input.')
        check(len(roots) == 1, 'BIDS export requires a single verified Step 3 dataset.')
        root, = roots
    else:
        root = folder.parent / 'bids'
        records = {str(folder.parent / rel): value for rel, value in archived.items()
                   if rel.startswith('bids/') and is_mapping(rel)}

    visits = defaultdict(dict)
    for (ptid, pair_id), decisions in selected.items():
        check(len(decisions) == 1, 'The Step 3 layout requires one resting run per session.')
        row, = decisions.values()
        sub, ses = row['sub'], row['ses']
        check(sub == 'sub-' + ptid.replace('_', '') and ses == 'ses-' + pair_id,
              'BIDS export requires Image ID sessions.')
        visits[sub][ses] = row

    existing = target.exists()
    files = set()

    def emit(rel, *, content=None, digest=None):
        path = target / rel
        check(path.resolve() == path and path not in files, 'Redirected or duplicate BIDS export path.')
        files.add(path)
        if not existing:
            path.parent.mkdir(parents=True, exist_ok=True)
        if content is not None:
            if not existing:
                path.write_bytes(content)
            check(path.read_bytes() == content, f'Exported metadata changed: {rel}')
            return
        source = root / rel
        check(source.resolve() == source and source.is_file(), f'Missing or redirected BIDS input: {rel}')
        if archived is not None:
            check(archived.get('bids/' + rel) == digest, f'Archive and participant mapping disagree: {rel}')
        if not existing:
            shutil.copyfile(source, path)
        check(not path.samefile(source) and sha(path) == digest and (not existing or sha(source) == digest),
              f'Changed BIDS input or exported copy: {rel}')

    def encoded(data):
        return (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + '\n').encode()

    emit('dataset_description.json', content=encoded(dict(Name='ADNI eligible sessions', DatasetType='raw',
                                                         BIDSVersion='1.10.0')))
    emit('.bidsignore', content=MAPPING_IGNORE.encode())
    completed = 0
    for sub, approved in visits.items():
        relative = mapping_path(sub).as_posix()
        source = root / relative
        if str(source) not in records:
            source = root / 'sourcedata' / f'{sub}.json'
        check(source.resolve() == source and source.is_file() and records.get(str(source)) == sha(source),
              f'Missing or changed Step 3 mapping for {sub}.')
        evidence[str(source)] = records[str(source)]
        participant = runs.load(source)
        validate_participant(participant)
        sessions = [s for s in participant['Sessions'] if s['SessionID'] in approved]
        check(participant['BIDSSubjectID'] == sub and len(sessions) == len(approved),
              'An approved session is missing from the participant record.')
        emit(relative, content=encoded(session_mapping(participant, sessions)))
        for session in sessions:
            ses = session['SessionID']
            row = approved[ses]
            names = []
            for role, prefix in (('FMRI', 'epi'), ('T1', 'mt1')):
                scan = session[role]
                check(scan['ImageID'] == row[prefix + '_image_id'] and scan['StudyDate'] == row[prefix + '_date'],
                      'Approved acquisition differs from the participant record.')
                stem = scan['BIDSStem']
                emit(stem + '.nii.gz', digest=scan['NiftiSHA256'])
                emit(stem + '.json', digest=scan['BIDSJSONSHA256'])
                names.append(str(Path(stem + '.nii.gz').relative_to(Path(sub) / ses)))
            emit(f'{sub}/{ses}/{sub}_{ses}_scans.tsv', content=('filename\n' + '\n'.join(names) + '\n').encode())
            completed += 1
            if progress:
                progress(completed)
    check(all(not p.is_symlink() and (p.is_dir() or p in files) for p in target.rglob('*')),
          'Unexpected files in the BIDS export. Preserve it separately before rerunning.')
