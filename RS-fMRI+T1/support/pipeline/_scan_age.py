"""Portable scan-age evidence and verified merged clinical inputs."""
from collections import defaultdict
from pathlib import Path
import json

from support.start._step_paths import merge_receipt
from support.pipeline._participant_metadata import (VERIFICATION, is_mapping, mapping_files,
                                                    session_identity, validate_participant, verification_record)
from support.pipeline._scan_contract import image_id, scan_date, selected_rows, pair_mapping
from support.pipeline._session_mapping import study_selection, mapped_scan
from support.pipeline._shared import finish, read, sha, snapshot, unchanged, verify_bundle
from support.start._study import selection_receipt

AGE_FIELDS = ('PTID', 'IMAGE_ID', 'MRI_STUDY_DATE', 'Age', 'Phase', 'SERIES_UID', 'collection_file', 'collection_row')


def write_scan_ages(study, target):
    """Write original selected EPI age evidence, with source row provenance."""
    receipt_path, proof = selection_receipt(Path(study), study_selection(Path(study)))
    if 'ages' in proof['outputs']:
        rows = read(proof['outputs']['ages']['path'], AGE_FIELDS)
    else:
        rows = selected_ages(receipt_path, proof)
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    _write_fixed(target, rows, AGE_FIELDS)
    return target


def selected_ages(receipt_path, proof):
    input_paths = [receipt_path, *[m['path'] for group in ('inputs', 'outputs') for m in proof[group].values()]]
    hashes = snapshot(input_paths)
    for group in ('inputs', 'outputs'):
        if any(hashes[str(Path(m['path']).resolve())] != m['sha256'] for m in proof[group].values()):
            raise ValueError('Selection evidence changed.')
    sources = {m['path']: read(m['path']) for k, m in proof['inputs'].items() if k.startswith('collection_')}
    selected = selected_rows(proof)
    pair_mapping(proof, selected)
    series = {(r['PTID'], r['IMAGE_ID'], r['MRI_STUDY_DATE']): r.get('SERIES_UID', '')
              for r in selected if r['MODALITY'] == 'EPI'}
    rows = []
    for row in read(proof['outputs']['rows']['path']):
        if row['MODALITY'] != 'EPI':
            continue
        key = (row['PTID'], row['IMAGE_ID'], row['MRI_STUDY_DATE'])
        if key not in series:
            continue
        raw = sources[row['SOURCE_FILE']][int(row['SOURCE_ROW']) - 1]
        rows.append(dict(zip(AGE_FIELDS, (*key, raw.get('Age', raw.get('SEARCH_AGE', '')),
                         row['SEARCH_PHASE'], series[key], row['SOURCE_FILE'], row['SOURCE_ROW']))))
    if {tuple(row[k] for k in AGE_FIELDS[:3]) for row in rows} != set(series):
        raise ValueError('Missing collection row for a selected EPI.')
    unchanged(hashes)
    return rows


def direct_inputs(study, folder, *, need_age, need_qc):
    """Read age and QC from the participant evidence pinned by direct Step 4B."""
    from support.pipeline._participant_metadata import read_participant, step3_subject
    from support.pipeline._preprocessing_inputs import VERSION
    from support.pipeline._shared import read_json
    from support.start._imaging import cohort_inputs
    from support.start._step_paths import processing_path, processing_subjects

    scoped = processing_subjects(study, 'Step04B')
    folders = scoped.values() if scoped else [processing_path(study, 'Step04B')]
    ages, quality, hashes = [], {}, {}
    incomplete = False
    for runtime in folders:
        cohort = runtime / 'cohort.json'
        if not cohort.is_file():
            continue
        binding = read_json(cohort)
        receipt = Path(binding['receipt'])
        record = read_json(receipt)
        if record.get('version') != VERSION:
            incomplete = True
            continue  # Step 4A bindings have their own selection receipt.
        _, plans = cohort_inputs(runtime)
        inputs = record['inputs']
        participants = {}
        for plan in plans:
            sub = 'sub-' + plan['subject']
            if 'record_' + sub not in inputs:
                incomplete = True
                continue  # Earlier input lists have only the participant mappings.
            if sub not in participants:
                path = Path(inputs[plan['mapping']]['path'])
                participants[sub] = step3_subject(path, read_participant(path))
            selected = participants[sub]
            if not selected:
                incomplete = True
                continue  # Standalone imports require reviewed clinical evidence.
            hashes.update({str(cohort): sha(cohort), str(receipt): binding['sha256']})
            for key in (plan['mapping'], 'record_' + sub):
                source = inputs[key]
                hashes[source['path']] = source['sha256']
            iid = plan['epi_image_id']
            if need_age:
                rows = [row for row in selected['ages'] if row['IMAGE_ID'] == iid]
                if not rows:
                    raise ValueError(f'Missing scan age evidence for I{iid}.')
                ages.extend(rows)
            if need_qc:
                rows = [row for row in selected['quality'] if row['IMAGE_ID'] == iid]
                if len(rows) != 1 or iid in quality:
                    raise ValueError(f'Missing or duplicate participant source QC for I{iid}.')
                quality[iid] = rows[0]
    if not hashes:
        return None, None
    if incomplete:
        raise ValueError('Incomplete participant clinical evidence. Supply reviewed --scan-links and --source-qc.')
    age_path = folder / 'scan-age.tsv' if need_age else None
    qdir = folder / 'participant-source-qc' if need_qc else None
    return write_clinical_inputs(age_path, qdir, ages, quality, hashes, 'verified_participant_records')


def portable_inputs(study, files, mapping, inputs, *, need_age, need_qc):
    """Validate the receipt-covered, participant-derived BIDS verification record."""
    dataset = study / 'bids'
    record = dataset / VERIFICATION
    paths = [record, dataset / 'dataset_description.json', *mapping_files(dataset)]
    for path in paths:
        if path.resolve() != path:
            raise ValueError('Redirected archived clinical evidence: ' + str(path))
    # The merge receipt commits the record and every mapping. The description
    # is checked against the record by verification_record and snapshotted too.
    for path in (record, *paths[2:]):
        name = path.relative_to(study).as_posix()
        if files.get(name) != sha(path):
            raise ValueError('Archived clinical evidence changed: ' + name)
    inputs.extend(paths)
    hashes = snapshot(inputs)
    if any(hashes[str(path)] != files[path.relative_to(study).as_posix()] for path in (record, *paths[2:])):
        raise ValueError('Archived clinical evidence changed during verification.')
    data = verification_record(dataset)
    if data.get('version') != 2:
        raise ValueError('Standalone clinical evidence requires a merged verification record.')
    selected, seen_pairs = {}, set()
    for path in paths[2:]:
        participant = json.loads(path.read_text())
        validate_participant(participant)
        for session in participant['Sessions']:
            fmri = session['FMRI']
            pair = participant['BIDSSubjectID'], session['SessionID']
            approved = mapped_scan(mapping, *pair, fmri['ImageID'], fmri['StudyDate'])
            seen_pairs.add(pair)
            identity = (participant['SubjectID'], image_id(fmri['ImageID']), scan_date(fmri['StudyDate']))
            if approved['subject_id'] != identity[0] or identity[1] in selected:
                raise ValueError('Conflicting standalone clinical scan identity.')
            selected[identity[1]] = (identity, fmri.get('SeriesInstanceUID', ''))
    if set(mapping) != seen_pairs or seen_pairs != {(p['bids_subject_id'], p['bids_session_id']) for p in data['pairs']}:
        raise ValueError('Standalone clinical mapping differs from the merged cohort.')
    ages, quality = defaultdict(list), {}
    for field, needed in (('ages', need_age), ('quality', need_qc)):
        if not needed:
            continue
        for row in data[field]:
            iid = image_id(row['IMAGE_ID'])
            identity = (row['PTID'], iid, scan_date(row['MRI_STUDY_DATE']))
            if iid not in selected or identity != selected[iid][0]:
                raise ValueError('Standalone scan-age or source QC identity conflicts with mapping.')
            uid = selected[iid][1]
            if uid and row.get('SERIES_UID') != uid:
                raise ValueError('Standalone scan-age or source QC series conflicts with mapping.')
            if field == 'ages':
                item = {k: row[k] for k in AGE_FIELDS}
                if item not in ages[identity]:
                    ages[identity].append(item)
            else:
                if row['MODALITY'] != 'EPI' or row['SOURCE_QC_STATUS'] not in {'pass', 'pending', 'blocked'}:
                    raise ValueError('Invalid standalone source QC evidence.')
                if iid in quality and quality[iid] != row:
                    raise ValueError('Conflicting standalone source QC for image I' + iid)
                quality[iid] = row
    unchanged(hashes)
    return ages, quality, set(mapping), hashes


def merged_inputs(study, folder, *, need_age=True, need_qc=True):
    """Rebuild evidence only from files covered by the merge receipt."""
    from support.workflow._archive_review import merged_mapping
    study, folder = Path(study).resolve(), Path(folder).resolve()
    receipt_path = merge_receipt(study)
    receipt = json.loads(receipt_path.read_text())
    if receipt.get('imaging_review') != 'pending_review':
        raise ValueError('Merged clinical review requires completed imaging evidence.')
    mapping = merged_mapping(study)
    files = receipt['files']
    inputs = [receipt_path, merge_receipt(study).with_name('bids_session_mapping.tsv'), study / '03-imaging/merged-review.json']
    if 'bids/' + VERIFICATION in files:
        ages, quality, seen_pairs, hashes = portable_inputs(
            study, files, mapping, inputs, need_age=need_age, need_qc=need_qc)
    elif any(name.startswith('archive-records/') and len(parts := Path(name).parts) > 2
             and parts[2].startswith('source-') for name in files):
        raise ValueError('A participant ZIP lacks verified scan-age or source QC records. '
                         'Repack with the Step 1 selection or provide reviewed --scan-links and --source-qc.')
    else:
        batches = defaultdict(dict)
        for name, expected in files.items():
            parts = Path(name).parts
            if len(parts) < 5 or parts[0] != 'archive-records' or not parts[1].startswith('batch-'):
                continue
            relevant = (parts[2] == 'cohort_metadata' and parts[3:5] == ('evidence', 'scan-age.tsv') or
                        parts[2] == 'cohort_metadata' and parts[3:6] == ('evidence', '01-selection', 'source-qc') or
                        parts[3] == 'bids' and is_mapping(name))
            if not relevant:
                continue
            path = (study / name).resolve()
            if not path.is_relative_to(study) or path != study / name or sha(path) != expected:
                raise ValueError('Archived clinical evidence changed: ' + name)
            batches[parts[1]][name] = path
            inputs.append(path)
        hashes = snapshot(inputs)
        if any(hashes[str(path)] != files[name] for paths in batches.values() for name, path in paths.items()):
            raise ValueError('Archived clinical evidence changed during verification.')
        ages, quality, seen_pairs = defaultdict(list), {}, {}
        for batch, paths in batches.items():
            members = [p for n, p in paths.items() if Path(n).parts[3] == 'bids' and is_mapping(n)]
            if not members:
                continue
            selected = {}
            for path in members:
                data = json.loads(path.read_text())
                validate_participant(data)
                for item in data['Sessions']:
                    fmri = item['FMRI']
                    pair = (data['BIDSSubjectID'], item['SessionID'])
                    approved = mapped_scan(mapping, *pair, fmri['ImageID'], fmri['StudyDate'])
                    identity = (data['SubjectID'], image_id(fmri['ImageID']), scan_date(fmri['StudyDate']))
                    if approved['subject_id'] != identity[0]:
                        raise ValueError('Conflicting batch membership for clinical scan.')
                    session = session_identity(item)
                    if pair in seen_pairs and seen_pairs[pair] != session:
                        raise ValueError('Conflicting batch membership for clinical scan.')
                    seen_pairs[pair] = session
                    selected[identity[1]] = identity
            base = study / 'archive-records' / batch / 'cohort_metadata/evidence'
            age = base / 'scan-age.tsv'
            qdir = base / '01-selection/source-qc'
            if need_age:
                if age not in paths.values():
                    raise ValueError('Missing archived scan-age evidence; supply reviewed --scan-links.')
                for row in read(age, AGE_FIELDS):
                    iid = image_id(row['IMAGE_ID'])
                    if iid not in selected:
                        continue
                    identity = (row['PTID'], iid, scan_date(row['MRI_STUDY_DATE']))
                    if identity != selected[iid]:
                        raise ValueError('Archived scan-age identity conflicts with batch mapping.')
                    item = {k: row[k] for k in AGE_FIELDS}
                    if item not in ages[identity]:
                        ages[identity].append(item)
            if need_qc:
                artifact, table = qdir / 'artifact.json', qdir / 'image_qc.tsv'
                if artifact not in paths.values() or table not in paths.values():
                    raise ValueError('Missing archived source QC evidence; supply reviewed --source-qc.')
                record = verify_bundle(qdir, 'source_qc_v1')
                if 'image_qc.tsv' not in record['outputs_sha256'] or any(qdir / f not in paths.values() for f in record['outputs_sha256']):
                    raise ValueError('Source QC output is not covered by the archive receipt.')
                for row in read(table, ('PTID', 'IMAGE_ID', 'MRI_STUDY_DATE', 'MODALITY', 'SOURCE_QC_STATUS')):
                    iid = image_id(row['IMAGE_ID'])
                    if iid not in selected:
                        continue
                    if (row['PTID'], iid, scan_date(row['MRI_STUDY_DATE'])) != selected[iid] or row['MODALITY'] != 'EPI':
                        raise ValueError('Archived source QC conflicts with batch mapping.')
                    if iid in quality and quality[iid] != row:
                        raise ValueError('Conflicting archived source QC for image I' + iid)
                    quality[iid] = row
    if set(seen_pairs) != set(mapping):
        raise ValueError('Missing batch participant mapping for the merged cohort.')
    if need_age:
        for values in ages.values():
            if len({(r['Age'], r['Phase'], r['SERIES_UID']) for r in values}) != 1:
                raise ValueError('Conflicting archived scan-age evidence.')
    expected_ids = {image_id(row['epi_image_id']) for row in mapping.values()}
    if need_age and {key[1] for key in ages} != expected_ids:
        raise ValueError('Missing scan-age evidence for a merged EPI.')
    if need_qc and set(quality) != expected_ids:
        raise ValueError('Missing source QC evidence for a merged EPI.')
    output = folder / 'merged-clinical-inputs'
    output.mkdir(parents=True, exist_ok=True)
    age_path = output / 'scan-age.tsv' if need_age else None
    qdir = output / 'source-qc' if need_qc else None
    rows = [row for key in sorted(ages) for row in ages[key]]
    return write_clinical_inputs(age_path, qdir, rows, quality, hashes, 'verified_merged_batches')


def write_clinical_inputs(age_path, qdir, ages, quality, hashes, source):
    unchanged(hashes)
    if age_path:
        _write_fixed(age_path, ages, AGE_FIELDS)
    if qdir:
        qdir.mkdir(exist_ok=True)
        qrows = [quality[k] for k in sorted(quality)]
        _write_fixed(qdir / 'image_qc.tsv', qrows, list(qrows[0]))
        artifact = qdir / 'artifact.json'
        if artifact.exists():
            record = verify_bundle(qdir, 'source_qc_v1')
            unchanged(record['inputs_sha256'])
            if record['inputs_sha256'] != hashes:
                raise ValueError('Source QC inputs changed.')
        else:
            finish(qdir, 'source_qc_v1', hashes, {'source': source})
    unchanged(hashes)
    return age_path, qdir


def _write_fixed(path, rows, fields):
    import csv
    from io import StringIO
    from support.start._study import fixed_text
    stream = StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=fields, delimiter='\t', lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    fixed_text(path, stream.getvalue())
