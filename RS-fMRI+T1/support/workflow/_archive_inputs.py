"""Keep each participant's Step 4A inputs portable across archive batches."""
from pathlib import Path

from support.pipeline._participant_metadata import (ROLES, VERIFICATION, mapping_path, participant_source,
                                                   selection_digest, selection_records, step3_subject, verification_record)
from support.pipeline._shared import read_json, sha, true
from support.workflow._archive_files import require


def participant_inputs(data, participant):
    """Select only the rows belonging to this participant, including held EPI decisions."""
    ptid = participant['SubjectID']
    ids = {s['FMRI']['ImageID'] for s in participant['Sessions']}
    result = dict(selection_sha256=data['selection_sha256'],
                images=[r for r in data['images'] if r['PTID'] == ptid],
                pairs=[r for r in data['pairs'] if r['subject_id'] == ptid],
                epi=[r for r in data['epi'] if r['PTID'] == ptid],
                ages=[r for r in data['ages'] if r['PTID'] == ptid],
                quality=[r for r in data['quality'] if r['IMAGE_ID'] in ids],
                phase={role: {iid: rows for iid, rows in scans.items() if iid in ids}
                       for role, scans in data['phase'].items()},
                phase_sources=data.get('phase_sources', {}),
                timing={iid: item for iid, item in data['timing'].items() if iid in ids},
                timing_sources=data['timing_sources'])
    if data.get('version') == 2:
        sources = {iid: data['sources'][iid] for iid in ids}
        result['sources'] = sources
        result['selection_sha256'] = selection_digest(sources)
        result.pop('phase_sources')
    paths = {path for item in result['timing'].values() for path, *_ in item['matches']}
    result['timing_sources'] = {path: data['timing_sources'][path] for path in paths}
    return result


def validate_inputs(data, participant, mapping_hash, sidecars):
    """Require exactly the selected pairs and their own source records in each package."""
    ptid = participant['SubjectID']
    sessions = {s['SessionID']: s for s in participant['Sessions']}
    scans = {s[role]['ImageID']: (s[role], modality) for s in sessions.values()
             for role, modality in ROLES.items()}
    epis = {s['FMRI']['ImageID'] for s in sessions.values()}
    require(data['mapping_sha256'] == mapping_hash and data['version'] in (1, 2),
            f'Step 4A evidence differs from the participant mapping: {ptid}')
    selection = data['selection_sha256']
    require(isinstance(selection, str) and len(selection) == 64 and set(selection) <= set('0123456789abcdef'),
            'Invalid Step 1 selection digest.')
    if data['version'] == 2:
        sources = data['sources']
        require(set(sources) == epis and selection == selection_digest(sources),
                f'Step 1 selection sources differ for {ptid}.')
    for session in sessions.values():
        recorded = session.get('Source', {}).get('SelectionSHA256')
        if data['version'] == 2:
            source = sources[session['FMRI']['ImageID']]
            selected = source['selection_sha256']
            require(source['batch'] == session['BatchID'] and isinstance(source['phase_sources'], dict)
                    and isinstance(selected, str) and len(selected) == 64
                    and set(selected) <= set('0123456789abcdef'),
                    f'Invalid Step 1 source for {ptid}.')
        else:
            selected = selection
        require(not recorded or recorded == selected, f'Step 1 selection differs for {ptid}.')
    images = {r['IMAGE_ID']: r for r in data['images']}
    uids = {}
    require(len(images) == len(data['images']) and images.keys() == scans.keys(),
            f'Missing or unexpected selected scans for {ptid}.')
    for iid, (scan, modality) in scans.items():
        row = images[iid]
        uid = scan.get('SeriesInstanceUID')
        if uid is None:
            uid = sidecars['bids/' + scan['BIDSStem'] + '.json']['SeriesInstanceUID']
        uids[iid] = uid
        require((row['PTID'], row['MODALITY'], row['MRI_STUDY_DATE'], row['SERIES_UID']) ==
                (ptid, modality, scan['StudyDate'], uid)
                and row.get('SOURCE_QC_STATUS', 'pass') == 'pass'
                and true(row['PAIR_SELECTED']) and row['DOWNLOAD_TIER'] == 'source_qc_pass',
                f'Selection identity or QC differs for I{iid}.')
    pairs = {r['bids_session_id']: r for r in data['pairs']}
    require(len(pairs) == len(data['pairs']) and pairs.keys() == sessions.keys(),
            f'Step 1 pair inventory differs for {ptid}.')
    for ses, session in sessions.items():
        pair = pairs[ses]
        require((pair['subject_id'], pair['bids_subject_id']) == (ptid, participant['BIDSSubjectID']),
                f'Pair participant differs for {ses}.')
        for role, field in [('FMRI', 'epi'), ('T1', 't1')]:
            scan = session[role]
            require((pair[field + '_image_id'], pair[field + '_date']) == ('I' + scan['ImageID'], scan['StudyDate']),
                    f'Step 1 pair differs for {ses}.')
    decisions = {r['EPI_IMAGE_ID']: r for r in data['epi']}
    require(epis <= decisions.keys() and len(decisions) == len(data['epi'])
            and all(r['PTID'] == ptid for r in decisions.values()), f'Invalid EPI decisions for {ptid}.')
    for field in ('ages', 'quality'):
        rows = data[field]
        require({r['IMAGE_ID'] for r in rows} == epis and all(r['PTID'] == ptid for r in rows),
                f'Missing or unexpected {field} for {ptid}.')
    for row in data['ages'] + data['quality']:
        scan = scans[row['IMAGE_ID']][0]
        require((row['MRI_STUDY_DATE'], row['SERIES_UID']) == (scan['StudyDate'], uids[row['IMAGE_ID']]),
                f'Scan age or quality identity differs for {ptid}.')
    require(len(data['quality']) == len(epis) and all(
        row['QC_STATUS'] == 'pass' and row.get('SOURCE_QC_STATUS', 'pass') == 'pass'
        for row in data['quality']),
            f'Failed or duplicate source QC for {ptid}.')
    require(all(path in data['timing_sources'] for item in data['timing'].values()
                for path, *_ in item['matches']), f'Missing slice timing source for {ptid}.')
    require(data['timing'].keys() <= epis and all(rows.keys() <= epis for rows in data['phase'].values()),
            f'Unexpected phase or slice timing evidence for {ptid}.')


def add_inputs(dataset, people, *, selected=False):
    """Freeze the checked selection inside each ZIP manifest, without copying the cohort tables."""
    if (dataset / VERIFICATION).is_file():
        if selected:
            verification = dataset / VERIFICATION
            description = read_json(dataset / 'dataset_description.json')
            require(verification.resolve() == verification and sha(verification) ==
                    description.get('ADNIVerificationSHA256'), 'Step 3 verification evidence changed during packing.')
            data = read_json(verification)
        else:
            data = verification_record(dataset)
    else:
        if not any(dataset.glob('sub-*/sub-*_mapping.json')):
            return
        if selected:
            sources = set()
            for bundle in people.values():
                sub = bundle.meta['bids_subject']
                name = 'bids/' + mapping_path(sub).as_posix()
                if sub and name in bundle.files:
                    record = read_json(bundle.files[name][0])
                    for session in record['Sessions']:
                        source = session.get('Source', {})
                        sources.add((source.get('SelectionReceipt'), source.get('SelectionSHA256')))
            if not sources:
                return
            require(len(sources) == 1, 'Different Step 1 selection sources for selected participants.')
            receipt, fingerprint = sources.pop()
            source = dict(selection=receipt, selection_sha256=fingerprint)
        else:
            source = participant_source(dataset)
        receipt = source.get('selection')
        # A current Step 3 record carries its own QC and age evidence. Replay
        # the original selection only for older datasets without that record.
        missing = {}
        for ptid, bundle in people.items():
            sub = bundle.meta['bids_subject']
            name = 'bids/' + mapping_path(sub).as_posix()
            if not sub or name not in bundle.files:
                continue
            if 'evidence/Step03/subject.json' in bundle.files:
                participant = read_json(bundle.files[name][0])
                data = step3_subject(dataset / mapping_path(sub), participant)
                if data:
                    record = dict(version=1, mapping_sha256=bundle.expected[name], verification_sha256=None, **data)
                    sidecars = {key: read_json(path) for key, (path, *_) in bundle.files.items()
                                if key.startswith('bids/' + sub + '/ses-') and key.endswith('.json')}
                    validate_inputs(record, participant, bundle.expected[name], sidecars)
                    bundle.meta['step4a'] = record
                    continue
            missing[ptid] = bundle
        if not missing or not receipt or not Path(receipt).is_file():
            return
        people = missing
        data = selection_records(receipt)
        if not data:
            return
        require(data['selection_sha256'] == source['selection_sha256'], 'Step 1 selection changed before packing.')
    description = read_json(dataset / 'dataset_description.json')
    for bundle in people.values():
        sub = bundle.meta['bids_subject']
        if not sub:
            continue
        name = 'bids/' + mapping_path(sub).as_posix()
        if name not in bundle.files:
            continue
        participant = read_json(bundle.files[name][0])
        record = dict(version=data.get('version', 1), mapping_sha256=bundle.expected[name],
                      verification_sha256=description.get('ADNIVerificationSHA256'),
                      **participant_inputs(data, participant))
        sidecars = {key: read_json(path) for key, (path, *_) in bundle.files.items()
                    if key.startswith('bids/' + sub + '/ses-') and key.endswith('.json')}
        validate_inputs(record, participant, bundle.expected[name], sidecars)
        bundle.meta['step4a'] = record
    if (dataset / VERIFICATION).is_file() and not selected:
        require(verification_record(dataset) == data, 'Step 3 verification evidence changed during packing.')


def merged_inputs(records, mappings):
    """Derive a fresh binding input from checked ZIPs, retaining the source of every EPI."""
    tables = {key: {} for key in ('images', 'pairs', 'epi', 'ages', 'quality')}
    ages = {}
    phase, timing, paths, sources = {}, {}, {}, {}
    for record, sessions in records:
        for field, key in [('images', 'IMAGE_ID'), ('pairs', 'bids_session_id'), ('epi', 'EPI_IMAGE_ID'),
                           ('quality', 'IMAGE_ID')]:
            for row in record[field]:
                previous = tables[field].setdefault(row[key], row)
                if field == 'images' and row['MODALITY'] == 'T1':
                    # A reused T1w can have a different source table path or row in each batch.
                    keys = ('PTID', 'MRI_STUDY_DATE', 'MODALITY', 'SERIES_UID', 'QC_STATUS', 'SOURCE_QC_STATUS',
                            'ELIGIBLE', 'EXCLUSION_REASONS', 'MANUFACTURER', 'FIELD_STRENGTH', 'SCANNER_MODEL')
                    require(all(previous.get(k) == row.get(k) for k in keys), f'Conflicting T1w evidence for I{row[key]}.')
                else:
                    require(previous == row, f'Conflicting {field} evidence for {row[key]}.')
        for row in record['ages']:
            iid = row['IMAGE_ID']
            value = (row['Age'], row['Phase'], row['SERIES_UID'])
            require(ages.setdefault(iid, value) == value, f'Conflicting scan age for I{iid}.')
            tables['ages'][iid, row['collection_file'], row['collection_row']] = row
        for session in sessions:
            iid = session['FMRI']['ImageID']
            source = (record['sources'][iid] if record['version'] == 2 else
                      dict(batch=session['BatchID'], selection_sha256=record['selection_sha256'],
                           phase_sources=record['phase_sources']))
            require(sources.setdefault(iid, source) == source, f'Conflicting selection for I{iid}.')
        for role, rows in record['phase'].items():
            selected = phase.setdefault(role, {})
            for iid, value in rows.items():
                require(selected.setdefault(iid, value) == value, f'Conflicting phase evidence for I{iid}.')
        # Identical local names can refer to different NFQ exports on different machines.
        aliases = {}
        for path, value in record['timing_sources'].items():
            alias = path if paths.get(path, value) == value else f'{value}/{Path(path).name}'
            require(paths.setdefault(alias, value) == value, f'Conflicting timing evidence for {path}.')
            aliases[path] = alias
        for iid, item in record['timing'].items():
            matches = [[aliases[path], *fields] for path, *fields in item['matches']]
            value = dict(item, matches=matches)
            require(timing.setdefault(iid, value) == value, f'Conflicting timing evidence for I{iid}.')
    return dict(version=2, mappings=mappings, sources=sources, selection_sha256=selection_digest(sources),
                **{key: list(rows.values()) for key, rows in tables.items()},
                phase=phase, timing=timing, timing_sources=paths)
