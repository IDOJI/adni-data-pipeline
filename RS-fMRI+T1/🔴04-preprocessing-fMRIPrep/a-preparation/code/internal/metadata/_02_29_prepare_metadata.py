"""Verify the source dataset and prepare separate copies of repaired sidecars."""
import hashlib
from importlib import import_module
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from support.pipeline import _scan_contract as conversion
from support.pipeline._participant_metadata import (VERIFICATION, mapping_files, paired_metadata,
                                                    participant_records, participant_rows, participant_source,
                                                    read_participant, step3_record_path, subject_evidence,
                                                    verification_record, write_subject)
from support.pipeline._shared import proof_files, read, read_json, resident, sha, unchanged

EVIDENCE = conversion.EVIDENCE
HASH_FIELDS = conversion.HASH_FIELDS
image_id = conversion.image_id
phase = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code.internal.metadata._02_27_restore_phase_encoding')
phase_repairs = phase.phase_repairs
timing_source = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code.internal.metadata._02_28_recover_timing')
philips_repairs = timing_source.philips_repairs


def _selected_paths(dataset, proof, evidence, excluded=()):
    """Rebuild every session from Step 1, including each copy of a shared T1w."""
    if proof.get('kind') != conversion.SELECTION_VERSION:
        raise ValueError('Step 3 images require a current Step 1 selection receipt.')
    rows = conversion.selected_rows(proof)
    by_id = {row['IMAGE_ID']: row for row in rows}
    included = [row for row in rows if row['PTID'] not in excluded]
    uids = {row['SERIES_UID'] for row in included}
    if not included or len(uids) != len(included) or '' in uids:
        raise ValueError('Missing or ambiguous Step 1 series UID.')
    expected = {}
    for pair in conversion.pair_mapping(proof, rows):
        if pair['subject_id'] in excluded:
            continue
        for modality in ('EPI', 'T1'):
            iid = pair[modality.lower() + '_image_id'][1:]
            path = conversion.pair_stem(pair, modality).with_suffix('.nii.gz')
            other = 't1_image_id' if modality == 'EPI' else 'epi_image_id'
            expected[str(path)] = dict(by_id[iid], matched_id=pair[other][1:])
    if len(evidence) != len(expected) or {row['BIDS_NIFTI'] for row in evidence} != expected.keys():
        raise ValueError('BIDS paths differ from the Step 1 selected pairs.')
    files = set(expected)
    files.update(path.removesuffix('.nii.gz') + '.json' for path in expected)
    actual = {str(path.relative_to(dataset)) for path in dataset.glob('sub-*/ses-*/*/*')
              if path.name.endswith(('.nii.gz', '.nii', '.json'))}
    if actual != files:
        raise ValueError('Missing or unexpected BIDS files for the Step 1 selected pairs.')
    return expected


def _verify_participants(dataset, run, evidence):
    """Cross-check the per-subject mapping against the verified acquisition inventory."""
    participants = participant_records(evidence, run.get('batch_id'))
    hashes = run.get('participant_hashes')
    actual = {p.stem for p in (dataset / 'sourcedata').glob('sub-*.json')}
    if not isinstance(hashes, dict) or hashes.keys() != participants.keys() or actual != participants.keys():
        raise ValueError('Missing or unexpected participant metadata.')
    for sub, expected in participants.items():
        path = dataset / 'sourcedata' / f'{sub}.json'
        if (path.resolve() != path or not path.is_file() or sha(path) != hashes[sub]
                or read_json(path) != expected):
            raise ValueError(f'Participant metadata changed or conflicts with the conversion evidence for {sub}.')


def _original_json_path(directory, run, source):
    """Use the input pinned by this conversion, even after a later Step 2 run."""
    if run['source_layout'] == 'Renamed':
        # Older in-place conversions moved the source and kept only this copy.
        return directory / 'original-json' / f"I{source['IMAGE_ID']}.json"
    original = run.get('original')
    if not isinstance(original, str) or not Path(original).is_absolute():
        raise ValueError('Missing or invalid Step 2 input path in the conversion record.')
    return Path(original) / conversion.original_stem(source).with_suffix('.json')


def _verify_enrichment(directory, run, row, source, meta, version):
    """Replay the exact Step 3 additions from the original converter output."""
    iid = row['SOURCE_IMAGE_ID']
    path = _original_json_path(directory, run, source)
    if path.resolve() != path or not resident(path):
        raise ValueError('Original JSON changed or is missing for I' + iid)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != row['ORIGINAL_JSON_SHA256']:
        raise ValueError('Original JSON changed or is missing for I' + iid)
    raw = json.loads(data)
    if not isinstance(raw, dict):
        raise ValueError('Expected an original JSON object for I' + iid)
    expected = (paired_metadata(raw, source, source['matched_id']) if version == 2
                else conversion.bids_metadata(raw, source))
    if row['DICOM_MANIFEST_SHA256'] and 'SeriesInstanceUID' in meta:
        expected.setdefault('SeriesInstanceUID', source['SERIES_UID'])
    return expected


def _verify_repairs(dataset, proof, repairs):
    """Recreate any additions from the original fields and Step 1 on a fresh binding."""
    with TemporaryDirectory() as tmp:
        stage = Path(tmp).resolve()
        rows = []
        for row, expected, sidecar in repairs:
            path = stage / sidecar.relative_to(dataset)
            path.parent.mkdir(parents=True, exist_ok=True)
            conversion.save(path, expected)
            rows.append(dict(row, CONVERTED_JSON_SHA256=sha(path)))
        phase = phase_repairs(stage, stage / EVIDENCE, proof, rows, images_root=dataset)
        timing = philips_repairs(stage, proof, rows, None, images_root=dataset)
        sidecars = {}
        for row, expected, sidecar in repairs:
            rel = sidecar.relative_to(dataset)
            if sha(stage / rel) != sha(sidecar):
                raise ValueError('BIDS sidecar differs from the verified Step 3 fields for I' + row['SOURCE_IMAGE_ID'])
            original = (json.dumps(expected, indent=2, allow_nan=False) + '\n').encode()
            sidecars[str(rel)] = dict(original_json_sha256=hashlib.sha256(original).hexdigest(),
                                      repaired_json_sha256=sha(sidecar))
        return dict(phase_encoding=phase, philips_nfq=timing, sidecars=sidecars)


def _audit_records(run, proof):
    if 'participant_files' not in run or run.get('portable'):
        return None, set()
    records, selection = conversion.conversion_inventory(Path(run['original']))
    if selection is None:
        return None, set()
    if selection.get('selection_sha256') != (run['step2'] or {}).get('selection_sha256'):
        raise ValueError('Step 2 audit and participant selection disagree.')
    excluded = conversion.incomplete_participants(records, selection['failures'], conversion.selected_rows(proof))
    return (records if selection['audit_only'] else None), excluded


def _verify_dicom(directory, row, audit):
    iid = row['SOURCE_IMAGE_ID']
    if audit is not None:
        expected = dict(audit.get(iid, {}))
        if not expected or expected.pop('CONVERTED_JSON_SHA256') != row['ORIGINAL_JSON_SHA256'] or any(
                row[key] != value for key, value in expected.items()):
            raise ValueError('DICOM source evidence changed for I' + iid)
        return
    path = directory / 'series' / f'I{iid}.json'
    if path.resolve() != path or not path.is_file() or sha(path) != row['DICOM_MANIFEST_SHA256']:
        raise ValueError('DICOM source evidence changed for I' + iid)
    source = read_json(path)
    if (source['image_id'], source['series_uid']) != (iid, row['SERIES_UID']) or not source['instances']:
        raise ValueError('DICOM source identity differs for I' + iid)


def portable_data(dataset):
    description = dataset / 'dataset_description.json'
    if (dataset / VERIFICATION).exists() or (description.is_file() and 'ADNIVerificationSHA256' in read_json(description)):
        return verification_record(dataset)
    data = subject_evidence(dataset)
    if not data:
        raise ValueError('Missing participant selection evidence for Step 4A.')
    return data


def publish_subjects(bind_dir, bound):
    """Retain each participant's decisions and effective inputs for the next step."""
    from support.pipeline._bound_plans import NAMES
    from support.start._study import fixed_text
    proof = proof_files(bound)
    plans = read_json(bind_dir / NAMES['plans'])
    decisions = read(bind_dir / NAMES['epi'])
    images = read(bind_dir / NAMES['images'])
    audits = read(bind_dir / NAMES['files'])
    prepared = bind_dir / 'metadata'
    report = read_json(prepared / 'preparation.json') if 'preparation_0' in proof['inputs'] else {}
    subjects = {r['PTID'] for r in decisions if conversion.PARTICIPANT.fullmatch(r.get('PTID', ''))}
    for ptid in subjects:
        target = bind_dir.parent / ptid if bind_dir.name == 'binding' else bind_dir / ptid
        selected = [r for r in plans if r['ptid'] == ptid]
        files = {}
        for name, hashes in report.get('sidecars', {}).items():
            relative = Path(name)
            if relative.parts[0] != 'sub-' + ptid.replace('_', ''):
                continue
            source = prepared / relative
            if not source.is_file():
                continue  # Older repairs can be embedded in the original BIDS dataset.
            digest = hashes['repaired_json_sha256']
            path = target / 'metadata' / relative
            if (source.resolve() != source or path.resolve() != path or '..' in relative.parts
                    or sha(source) != digest):
                raise ValueError(f'Invalid prepared JSON for {ptid}.')
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            fixed_text(path, source.read_text())
            if sha(path) != digest:
                raise ValueError(f'Prepared JSON copy changed for {ptid}.')
            files[str(path.relative_to(target))] = digest
        write_subject(target, 'Step04A', ptid, plans=selected, files_sha256=files,
                      decisions=[r for r in decisions if r['PTID'] == ptid],
                      images=[r for r in images if r['PTID'] == ptid],
                      audit=[r for r in audits if r.get('PTID') == ptid],
                      receipt_sha256=sha(bound), selection_sha256=proof['inputs']['pairing_receipt']['sha256'])


def local_receipt(dataset, out, data):
    """Index portable records for the same pair, scanner and cohort checks used downstream."""
    from support.pipeline._shared import write
    from support.pipeline._scan_age import AGE_FIELDS
    from support.start._study import settings

    folder = out / 'records'
    receipt = folder / 'pairs.json'
    local = not (dataset / VERIFICATION).is_file()
    verification = (folder if local else dataset) / VERIFICATION
    description = dataset / 'dataset_description.json'
    if description.is_symlink() or (description.exists() and not description.is_file()):
        raise ValueError('Invalid or redirected Step 3 dataset description.')
    if description.is_file():
        descriptor = read_json(description)
        if not descriptor.get('Name') or not descriptor.get('BIDSVersion'):
            raise ValueError('Step 3 dataset_description.json requires Name and BIDSVersion.')
    if folder.resolve() != folder or receipt.is_symlink():
        raise ValueError('Redirected Step 4A records.')
    if receipt.is_file():
        prior = proof_files(receipt)
        if (prior['inputs']['verification']['path'] != str(verification) or read_json(verification) != data
                or ('description' in prior['inputs']) != description.is_file()):
            raise ValueError('Step 3 input changed. Use a fresh preparation folder.')
        return receipt, prior
    if folder.exists():
        raise ValueError('Incomplete Step 4A records. Use a fresh preparation folder.')
    with TemporaryDirectory(dir=out, prefix='.records-') as tmp:
        stage = Path(tmp) / 'records'
        stage.mkdir()
        if local:
            settings(stage / VERIFICATION, data)
        digest = sha(stage / VERIFICATION if local else verification)
        files = {'candidates': 'images.csv', 'epi': 'epi.csv', 'mapping': 'mapping.tsv',
                 'download': 'selected.txt', 'ages': 'ages.tsv'}
        for key, field in [('candidates', 'images'), ('epi', 'epi'), ('mapping', 'pairs')]:
            write(stage / files[key], data[field])
        write(stage / files['ages'], data['ages'], AGE_FIELDS)
        (stage / files['download']).write_text(''.join('I' + r['IMAGE_ID'] + '\n' for r in data['images']))
        qc = stage / 'source-qc'
        qc.mkdir()
        write(qc / 'image_qc.tsv', data['quality'])
        settings(qc / 'artifact.json', dict(
            kind='source_qc_v1', inputs_sha256={str(verification): digest},
            outputs_sha256={'image_qc.tsv': sha(qc / 'image_qc.tsv')}))
        files.update(quality='source-qc/image_qc.tsv', quality_receipt='source-qc/artifact.json')
        inputs = dict(verification=dict(path=str(verification), sha256=digest))
        if description.is_file():
            inputs['description'] = dict(path=str(description), sha256=sha(description))
        if local:
            for path in mapping_files(dataset):
                record = step3_record_path(path, read_participant(path))
                inputs['record_' + path.parent.name] = dict(path=str(record), sha256=sha(record))
        outputs = {k: dict(path=str(folder / name), sha256=sha(stage / name)) for k, name in files.items()}
        settings(stage / receipt.name, dict(kind=conversion.VERSION, selection_sha256=data['selection_sha256'],
                                          inputs=inputs, outputs=outputs))
        if portable_data(dataset) != data:
            raise ValueError('Step 3 records changed during preparation.')
        stage.rename(folder)
    return receipt, proof_files(receipt)


def conversion_record(dataset, *, proof=None):
    """Read older conversion records or resolve the current inputs from participant JSON files."""
    record = dataset / EVIDENCE / 'conversion.json'
    if record.is_file():
        legacy = read_json(record)
        if 'participant_files' in legacy or any(dataset.glob('sub-*/sub-*_mapping.json')):
            raise ValueError('Conflicting conversion evidence and participant mappings.')
        return legacy
    if (dataset / VERIFICATION).is_file() or 'verification' in (proof or {}).get('inputs', {}):
        paths = mapping_files(dataset)
        return dict(source_layout='Copied', session_scheme='image_ids', sidecar_fields_version=2,
                    step2=None, selection=None, selection_sha256=None, participant_files=paths, portable=True)
    source = participant_source(dataset)
    if not source:
        return {}
    return dict(source_layout='Copied', session_scheme='image_ids', sidecar_fields_version=2,
                original=source['original'], step2=source if source['selection_sha256'] else None,
                selection=None, selection_sha256=None,
                participant_files=mapping_files(dataset))


def _evidence_rows(hashes):
    if isinstance(hashes, list):
        return [row for path in hashes for row in participant_rows(path)]
    return read(hashes, HASH_FIELDS)


def _series_directory(dataset, run):
    return (Path(run['original']) if 'participant_files' in run else dataset) / EVIDENCE


def verify_conversion(dataset, receipt, *, replayed=None):
    directory = dataset / EVIDENCE
    proof = proof_files(receipt) if receipt is not None else None
    run = conversion_record(dataset, proof=proof)
    if not run:
        raise ValueError('Missing participant JSON files or conversion evidence.')
    hashes = run.get('participant_files', directory / 'conversion-hashes.csv')
    if run.get('source_layout') == 'Original' and not run.get('selection_sha256'):
        raise ValueError('BIDS was organized without a Stage 1 selection. Convert the NIfTI files into a fresh '
                         'BIDS directory with the selection receipt before binding.')
    participant_input = run.get('source_layout') in ('Copied', 'Renamed')
    version = run.get('sidecar_fields_version', 0)
    if (type(version) is not int or version not in (0, 1, 2) or (version and not participant_input)
            or (run.get('source_layout') == 'Copied' and not version)
            or (version == 2 and run.get('source_layout') != 'Copied')
            or (version != 2 and 'participant_hashes' in run)):
        raise ValueError('Unsupported Step 3 sidecar fields version.')
    provenance = run['step2'] if participant_input else run
    portable = run.get('portable') and 'participant_files' in run
    if portable:
        data = portable_data(dataset)
        verification = (proof or {}).get('inputs', {}).get('verification')
        if (not verification or proof.get('selection_sha256') != data['selection_sha256']
                or read_json(verification['path']) != data):
            raise ValueError('Step 3 verification and selection disagree.')
    if participant_input and receipt is None:
        raise ValueError('Step 3 images require a current Step 1 selection receipt.')
    if provenance is not None and sha(receipt) != provenance['selection_sha256']:
        raise ValueError('Direct conversion evidence or selection receipt changed.')
    if 'participant_files' not in run and (sha(hashes) != run['evidence_sha256']
            or sha(directory / 'conversion-audit.tsv') != run['audit_sha256']):
        raise ValueError('Direct conversion evidence or selection receipt changed.')
    dicom_records = None
    if participant_input:
        if (run.get('session_scheme') != 'image_ids' or run['selection'] is not None
                or run['selection_sha256'] is not None or run.get('phase_encoding') or run.get('philips_nfq')):
            raise ValueError('Unexpected selection or repair records for Step 3 images.')
        evidence = (_evidence_rows(hashes) if 'participant_files' in run else
                    read(hashes, [*HASH_FIELDS, 'ORIGINAL_NIFTI', 'ORIGINAL_JSON_SHA256']))
        dicom_records, excluded = _audit_records(run, proof)
        selected = _selected_paths(dataset, proof, evidence, excluded)
        if version == 2 and 'participant_files' not in run:
            _verify_participants(dataset, run, evidence)
        signatures = {}
    else:
        evidence = read(hashes, HASH_FIELDS)
    previous = run.get('phase_encoding')
    if previous and previous['repairs']:
        phase_repairs(dataset, directory, proof_files(receipt), evidence,
                      recorded=previous, timing=run.get('philips_nfq'))
    if run.get('philips_nfq'):
        audit = run['philips_nfq']
        # Re-read the Stage 1 NFQ row and reproduce the only allowed metadata change.
        philips_repairs(dataset, proof_files(receipt), [dict(r) for r in evidence], audit.get('path'), recorded=audit)
    repairs = []
    for row in evidence:
        iid = image_id(row['SOURCE_IMAGE_ID'])
        output = dataset / row['BIDS_NIFTI']
        sidecar = output.with_suffix('').with_suffix('.json')
        if (not output.is_relative_to(dataset) or output.resolve() != output or sidecar.resolve() != sidecar
                or not output.is_file() or not sidecar.is_file()):
            raise ValueError('Recorded BIDS file is missing or moved for I' + iid)
        meta = read_json(sidecar)
        if participant_input:
            source = selected[row['BIDS_NIFTI']]
            if (row['SOURCE_IMAGE_ID'] != source['IMAGE_ID'] or row['SOURCE_PTID'] != source['PTID']
                    or row['STUDY_DATE'] != source['MRI_STUDY_DATE'] or row['MODALITY'] != source['MODALITY']
                    or row['ORIGINAL_NIFTI'] != str(conversion.original_stem(source).with_suffix('.nii.gz'))
                    or (not version and row['ORIGINAL_JSON_SHA256'] != row['CONVERTED_JSON_SHA256'])):
                raise ValueError('Original acquisition or sidecar differs from the selected pair for I' + iid)
            can_restore = version and (portable or provenance is not None) and row['DICOM_MANIFEST_SHA256']
            if can_restore and not row['SERIES_UID'] and 'SeriesInstanceUID' not in meta:
                # Current mappings store the UID in the image JSON rather than the mapping.
                row['SERIES_UID'] = source['SERIES_UID']
            if (not isinstance(meta, dict) or ('SeriesInstanceUID' not in meta and not can_restore)
                    or meta.get('SeriesInstanceUID', source['SERIES_UID']) != source['SERIES_UID']
                    or row['SERIES_UID'] != source['SERIES_UID']):
                raise ValueError('Missing or conflicting SeriesInstanceUID for I' + iid)
            if portable:
                if paired_metadata(meta, source, source['matched_id']) != meta:
                    raise ValueError('Step 3 sidecar identity changed for I' + iid)
            elif version:
                expected = _verify_enrichment(directory, run, row, source, meta, version)
                if json.dumps(expected, sort_keys=True, allow_nan=False) != json.dumps(meta, sort_keys=True, allow_nan=False):
                    if 'participant_files' not in run or row['MODALITY'] != 'EPI':
                        raise ValueError('BIDS sidecar differs from the verified Step 3 fields for I' + iid)
                    repairs.append((row, expected, sidecar))
            # A reused T1w gets a distinct BIDS JSON for each matched BOLD.
            signature = (row['NIFTI_SHA256'], row['ORIGINAL_JSON_SHA256'], row['DICOM_MANIFEST_SHA256'])
            if version != 2:
                signature += (row['CONVERTED_JSON_SHA256'],)
            if signatures.setdefault(iid, signature) != signature:
                raise ValueError('Conflicting copies of the same acquisition for I' + iid)
            conversion.bids_sidecar(output, meta, source, external=provenance is None and not can_restore)
        elif meta.get('ImageID') != iid or meta.get('SeriesInstanceUID', '') != row['SERIES_UID']:
            raise ValueError('Image ID or series UID changed at the recorded BIDS path for I' + iid)
        if run.get('session_scheme') == 'image_ids':
            if sha(output) != row['NIFTI_SHA256'] or sha(sidecar) != row['CONVERTED_JSON_SHA256']:
                raise ValueError('Image or sidecar changed at the recorded pair path for I' + iid)
        if run.get('source_layout') == 'Original':
            if run.get('session_scheme') != 'image_ids' and sha(output) != row['NIFTI_SHA256']:
                raise ValueError('Original-to-BIDS image changed for I' + iid)
            if not row['DICOM_MANIFEST_SHA256']:
                continue  # An externally prepared Original pair has no DICOM instance manifest.
        if portable or (participant_input and not row['DICOM_MANIFEST_SHA256'] and
                        ('participant_files' in run or provenance is None)):
            continue
        _verify_dicom(_series_directory(dataset, run), row, dicom_records)
    if repairs:
        report = _verify_repairs(dataset, proof, repairs)
        if replayed is not None:
            replayed.update(report)
    return hashes


def _check_files(folder, expected):
    if folder.resolve() != folder or not folder.is_dir():
        raise ValueError('Missing or redirected preparation directory.')
    actual = {p.relative_to(folder): sha(p) for p in folder.rglob('*') if p.is_file() and p.resolve() == p}
    if actual != expected or any(p.is_symlink() for p in folder.rglob('*')):
        raise ValueError('Prepared metadata or repair evidence changed. Use a fresh binding folder.')


def _repair_sources(direction, timing, proof):
    """Pin only sources used for a repair. Unavailable optional inputs can leave a pair on hold."""
    if 'verification' in proof['inputs']:
        return {}
    sources = {}
    if direction and direction['repairs']:
        sources.update({item['path']: item['sha256'] for item in direction['sources'].values()})
    if timing and timing['repairs']:
        sources.update(timing.get('sources') or {timing['path']: timing['sha256']})
        registry = Path(proof['inputs']['source_qc_receipt']['path']).with_name('qc_registry_summary.json')
        if registry.is_file():
            tables = read_json(registry)['sources']
            if 'MRIQC' in tables:
                sources[tables['MRIQC']['path']] = tables['MRIQC']['sha256']
    unchanged(sources)
    return sources


def prepare_metadata(dataset, proof, hashes, out, *, philips_nfq=None, rollback=None, replayed=None):
    """Publish only changed JSON files under the binding, preserving their BIDS paths."""
    dataset, out = Path(dataset).resolve(), Path(out).resolve()
    if out.is_relative_to(dataset) or dataset.is_relative_to(out):
        raise ValueError('Keep preparation outputs separate from the BIDS dataset.')
    evidence = _evidence_rows(hashes)
    records = [r for r in evidence if r['MODALITY'] == 'EPI']
    run = conversion_record(dataset, proof=proof)
    dicom_records, excluded = _audit_records(run, proof)
    participant_input = run.get('source_layout') in ('Copied', 'Renamed')
    enriched = participant_input and run.get('sidecar_fields_version') in (1, 2)
    staged = evidence if enriched else records
    if enriched:
        selected = _selected_paths(dataset, proof, evidence, excluded)
    out.mkdir(parents=True, exist_ok=True)
    target = out / 'metadata'
    prepared, originals = {}, {}
    with TemporaryDirectory(dir=out, prefix='.prepare-') as tmp:
        stage, publish = Path(tmp) / 'work', Path(tmp) / 'metadata'
        publish.mkdir()
        for record in staged:
            rel = Path(record['BIDS_NIFTI']).with_suffix('').with_suffix('.json')
            source = dataset / rel
            suffix = '_bold.json' if record['MODALITY'] == 'EPI' else '_T1w.json'
            if (rel.is_absolute() or '..' in rel.parts or source.resolve() != source or rel in originals
                    or not rel.name.endswith(suffix) or not record['SOURCE_IMAGE_ID'].isdecimal()):
                raise ValueError('Unexpected or duplicate sidecar path in the conversion evidence.')
            copy = stage / rel
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_bytes(source.read_bytes())
            originals[rel] = record['CONVERTED_JSON_SHA256']
            if sha(copy) != originals[rel]:
                raise ValueError('Sidecar changed before preparation.')
            if enriched:
                meta = read_json(copy)
                if 'SeriesInstanceUID' not in meta:
                    uid = selected[record['BIDS_NIFTI']]['SERIES_UID']
                    if ((run['step2'] is None and not run.get('portable')) or not record['DICOM_MANIFEST_SHA256']
                            or (record['SERIES_UID'] and record['SERIES_UID'] != uid)):
                        raise ValueError('Missing independent evidence for SeriesInstanceUID.')
                    record['SERIES_UID'] = uid
                    if not run.get('portable'):
                        _verify_dicom(_series_directory(dataset, run), record, dicom_records)
                    conversion.save(copy, {**meta, 'SeriesInstanceUID': uid})
                    record['CONVERTED_JSON_SHA256'] = sha(copy)
            elif participant_input:
                meta = read_json(copy)
                if 'ImageID' not in meta or not meta.get('TaskName'):
                    meta.setdefault('ImageID', record['SOURCE_IMAGE_ID'])
                    meta['TaskName'] = meta.get('TaskName') or 'rest'
                    conversion.save(copy, meta)
                    record['CONVERTED_JSON_SHA256'] = sha(copy)
        direction = phase_repairs(stage, stage / EVIDENCE, proof, records, images_root=dataset)
        timing = philips_repairs(stage, proof, records, philips_nfq, images_root=dataset)
        changed = {}
        for record in staged:
            rel = Path(record['BIDS_NIFTI']).with_suffix('').with_suffix('.json')
            before, after = originals[rel], record['CONVERTED_JSON_SHA256']
            if before == after:
                continue
            if sha(stage / rel) != after or sha(dataset / rel) != before:
                raise ValueError('Sidecar changed during preparation.')
            (publish / rel).parent.mkdir(parents=True, exist_ok=True)
            (stage / rel).rename(publish / rel)
            prepared[dataset / rel] = target / rel
            changed[str(rel)] = dict(original_json_sha256=before, repaired_json_sha256=after)
        report = dict(bids_root=str(dataset), phase_encoding=direction, philips_nfq=timing, sidecars=dict(changed))
        if replayed:
            # A fresh binding must retain the origin of previously repaired values.
            report['sidecars'].update(replayed['sidecars'])
            for key in ('phase_encoding', 'philips_nfq'):
                previous = replayed[key]
                if previous and previous['repairs']:
                    if report[key]:
                        report[key]['repairs'].update(previous['repairs'])
                    else:
                        report[key] = previous
        tables = _repair_sources(report['phase_encoding'], report['philips_nfq'], proof)
        conversion.save(publish / 'preparation.json', report)
        expected = {p.relative_to(publish): sha(p) for p in publish.rglob('*') if p.is_file()}
        if not target.exists() and not target.is_symlink():
            publish.rename(target)
            if rollback is not None:
                rollback.callback(shutil.rmtree, target)
        _check_files(target, expected)
        sources = {'preparation_0': target / 'preparation.json'}
        if participant_input and not run.get('portable'):
            for row in evidence:
                iid = row['SOURCE_IMAGE_ID']
                if enriched:
                    key = 'step2_json' if run['source_layout'] == 'Copied' else 'archived_json'
                    sources[f'{key}_{iid}'] = _original_json_path(dataset / EVIDENCE, run, selected[row['BIDS_NIFTI']])
                if dicom_records is not None:
                    sources['conversion_audit'] = Path(run['original']) / conversion.STEP2_AUDIT
                elif row['DICOM_MANIFEST_SHA256']:
                    sources[f'dicom_{iid}'] = _series_directory(dataset, run) / 'series' / f'I{iid}.json'
        for n, path in enumerate(sorted(tables)):
            sources[f'repair_source_{n}'] = Path(path)
        for n, (raw, updated) in enumerate(prepared.items()):
            sources[f'original_json_{n}'] = raw
            sources[f'prepared_json_{n}'] = updated
        if replayed:
            # Historical runs wrote repairs into Step 3. Preserve their recorded provenance.
            for n, rel in enumerate(originals, start=len(prepared)):
                if str(rel) in replayed['sidecars'] and dataset / rel not in prepared:
                    sources[f'original_json_{n}'] = dataset / rel
    return prepared, sources
