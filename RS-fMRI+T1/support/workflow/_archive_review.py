"""Read-only handoff from completed Image ID studies to joint Step 7 review."""
from importlib import import_module
from pathlib import Path
from copy import copy
import json
import re

from support.start._step_paths import merge_receipt
from support.workflow._archive_files import checked, digest, encoded, require
from support.pipeline._shared import read
from support.pipeline._participant_metadata import SUBJECT, subject_filename


def capture(folder, people, shared, datasets, prepared):
    """Check native receipts on the source host before recording portable evidence."""
    from support.start import _imaging as imaging
    from support.pipeline import _xcpd_review as xcpd
    from support.start._step_paths import processing_path, processing_study

    post = processing_path(processing_study(folder), 'Step05')
    app = xcpd.XcpdReview.completed_study(post / 'xcpd.json')
    identities = imaging.qc_pairs(post, app)
    checks = imaging.phase_checks(folder, identities)
    if not checks:
        return
    published = {}
    handoff_path = folder / 'preprocessed-pairs.json'
    if app.cfg.get('fmriprep_root') or handoff_path.is_file():
        from support.pipeline._preprocessed_pairs import verified_handoff

        handoff = verified_handoff(folder)
        require(handoff.get('fmriprep_root') == app.cfg.get('fmriprep_root'),
                'XCP-D input root differs from the verified preprocessing handoff.')
        published = {Path(case['pair']): case for case in handoff['acquisitions'] if case['status'] == 'published'}
        require(published.keys() == identities.keys(), 'Preprocessing and XCP-D pair inventories disagree.')
        shared.expected['evidence/03-imaging/preprocessed-pairs.json'] = digest(handoff_path)
        shared.expected['evidence/03-imaging/preprocessing.yaml'] = handoff['preprocessing_sha256']
        shared.expected['evidence/03-imaging/cohort.json'] = handoff['cohort_sha256']
    _, plans = imaging.cohort_inputs(folder)
    bound = {p['epi_image_id']: p for p in plans}
    shared.meta['policy'] = portable_policy(app.cfg)
    for pair, (sub, ses) in identities.items():
        subject = pair.parent.name
        data = people[subject].meta
        epi, t1, phase = checks[sub, ses]
        require(sub == data['bids_subject'] and ses == 'ses-' + pair.name, 'Unexpected processed identity.')
        prefix = Path('03-imaging') / pair.relative_to(folder)
        expected = people[subject].expected
        if pair in published:
            # Keep the frozen Step 4B hashes through ZIP writing, including FreeSurfer statistics.
            case = published[pair]
            expected[str(prefix / 'pair_metadata.json')] = case['metadata_sha256']
            for name, value in case['artifacts_sha256'].items():
                expected[str(prefix / checked(name))] = value
        plan = bound[epi]
        raw_hashes = {}
        for role in ('epi', 't1'):
            scan = plan[role]
            require(Path(scan['BIDS_ROOT']).resolve() == datasets[subject].resolve(),
                    'Use --bids with the dataset recorded in the preprocessing binding.')
            image = Path(scan['BIDS_NIFTI_PATH'])
            raw = Path(str(image).removesuffix('.gz')).with_suffix('.json')
            effective, before, after = prepared.get(raw, (raw, scan['JSON_SHA256'], scan['JSON_SHA256']))
            require(effective == Path(scan['BIDS_JSON_PATH']) and after == scan['JSON_SHA256'],
                    'BOLD or T1w sidecar differs from the verified preparation.')
            for path, value in ((image, scan['NIFTI_SHA256']), (raw, before)):
                raw_hashes['bids/' + str(path.relative_to(scan['BIDS_ROOT']))] = value
        expected.update(raw_hashes)
        stage = app.stage_dir(pair)
        ready = xcpd.load(stage / 'archive_ready.json')
        require(ready['config_id'] == app.config_id and ready['status'] == 'postprocessing_complete_final_QC_pending'
                and ready['subject'] == sub[4:] and ready['evidence'], 'Invalid completion receipt.')
        check_evidence(stage.parents[1], ready)
        for name, value in ready['evidence'].items():
            expected[str(prefix / checked(name))] = value
        source = xcpd.load(stage / 'pre_qc.json')
        require(source['config_id'] == app.config_id and source['rows'], 'Unexpected pre-QC configuration.')
        rows = app.merge(source['rows'])
        fields = (*xcpd.KEYS, 'pre_xcpd_qc_status', 'xcpd_status', 'xcpd_attempt', 'functional_outputs_valid')
        require(ready['runs'] == [{k: row.get(k) for k in fields} for row in rows], 'Changed XCP-D runs.')
        for row in rows:
            require((row['sub'], row['ses'], str(row['epi_image_id']), str(row['mt1_image_id'])) ==
                    (sub, ses, epi, t1), 'Processed run does not match phase evidence.')
            app.verify_final_output_files(row)
            if row.get('xcpd_status') == 'success':
                attempt = Path(row['xcpd_attempt'])
                manifest = xcpd.load(attempt / 'output_manifest.json')
                derivatives = prefix / attempt.relative_to(stage.parents[1]) / 'derivatives'
                for name, value in manifest.items():
                    expected[str(derivatives / checked(name))] = value
        record = next(r for r in data['pairs'] if r['bids_session_id'] == ses)
        record.update(phase, status='QC pending')
        data['status'] = 'QC pending'
        data['seed'] = app.cfg['random_seed']
        receipt = stage / 'archive_ready.json'
        receipt_sha256 = digest(receipt)
        expected[str(prefix / receipt.relative_to(stage.parents[1]))] = receipt_sha256
        data['review'].append(dict(pair=pair.name, source_config_id=app.config_id, phase=phase, raw=raw_hashes,
                                   epi=epi, t1=t1, receipt_sha256=receipt_sha256))


def check_evidence(pair, ready):
    for relative, expected in ready['evidence'].items():
        path = pair / checked(relative)
        require(path.resolve().is_relative_to(pair.resolve()) and digest(path) == expected,
                f'Changed completion evidence: {relative}')


def portable_policy(cfg):
    """Keep the scientific settings and omit machine-specific paths and quotas."""
    excluded = {'root', 'work_root', 'repo', 'preprocessing_root', 'fmriprep_root', 'templateflow', 'license', 'resources',
                '_config_id', 'run_id', 'mriqc_flags_file'}
    policy = {k: v for k, v in cfg.items() if k not in excluded}
    policy['resources'] = {'omp_nthreads': cfg['resources']['omp_nthreads']}
    return policy


def processing_record(data, metadata, step):
    """Read exactly one PTID-specific or historical record from a participant ZIP."""
    prefix = f'evidence/{step}/'
    names = [name for name in data['files'] if name.startswith(prefix)]
    if not names:
        return None
    current = prefix + subject_filename(data['subject'], step)
    require(len(names) == 1 and names[0] in (current, prefix + SUBJECT),
            f'Unexpected or conflicting {step} participant records.')
    record = metadata[names[0]]
    require(record['version'] == 1 and record['step'] == step and record['subject'] == data['subject'],
            f'Invalid {step} participant record.')
    return record


def held_participant(data, metadata):
    """Preserve documented holds without interpreting missing results as completed work."""
    pre = processing_record(data, metadata, 'Step04B')
    if pre is None:
        return False
    subject = data['subject']
    mapping = {r['bids_session_id'][4:]: (r['epi_image_id'][1:], r['t1_image_id'][1:]) for r in data['pairs']}
    decisions = {}
    for row in pre['sessions']:
        session = row['session']
        require(session not in decisions and mapping.get(session) == (row['epi_image_id'], row['t1_image_id']),
                'Step 4B participant decisions differ from the mapped scans.')
        require(row['status'] in ('published', 'held', 'skipped'), 'Invalid Step 4B decision.')
        decisions[session] = row['status']
    for name, expected in pre['files_sha256'].items():
        if name.startswith('images/'):
            path = '03-imaging/' + checked(name)
        else:
            parts = checked(name).split('/', 2)
            require(len(parts) == 3 and parts[0] == 'sessions' and decisions.get(parts[1]) == 'published',
                    'Unpublished Step 4B session file.')
            if not parts[1].startswith('EPII'):
                continue  # Historical pairs use separate execution and storage labels.
            path = f'03-imaging/results/{subject}/{parts[1]}/{parts[2]}'
        require(data['files'].get(path, {}).get('sha256') == expected, 'Changed Step 4B participant file.')
    if data['review']:
        require({s for s, status in decisions.items() if status == 'published'} == {r['pair'] for r in data['review']},
                'Step 4B participant sessions differ from the review.')
    if not decisions or not all(status in ('skipped', 'held') for status in decisions.values()):
        return False
    require(not data['review'] and processing_record(data, metadata, 'Step05') is None
            and not any(name.startswith('03-imaging/results/') for name in data['files']),
            'Held participant has unexpected imaging results.')
    return decisions.keys() == mapping.keys()


def participant_policy(data, metadata):
    """Accept a review only when its original completion evidence travels with the participant."""
    from support.pipeline._xcpd_contract import digest as config_digest, run_key
    from support.pipeline._xcpd_review import validate_qc_policy

    post = processing_record(data, metadata, 'Step05')
    policy = data['processing']['ProcessingSettings']['XCPD']
    if not policy:
        require(not data['review'] and post is None, 'Missing processing policy for reviewed sessions.')
        return None
    validate_qc_policy(policy)
    files = data['files']
    subject = data['subject']
    pairs = {name.removesuffix('/pair_metadata.json') for name in files
             if name.startswith('03-imaging/results/') and name.endswith('/pair_metadata.json')}
    require(pairs and pairs == {f"03-imaging/results/{subject}/{r['pair']}" for r in data['review']},
            'Incomplete participant review inventory.')
    runs = []
    executions, validations = {}, {}
    for item in data['review']:
        cid = item['source_config_id']
        require(re.fullmatch(r'[\w.-]+', cid) and cid not in ('.', '..'), 'Invalid source configuration.')
        pair = f"03-imaging/results/{subject}/{item['pair']}"
        stage = f'{pair}/s10/{cid}'
        receipt = stage + '/archive_ready.json'
        require(receipt in files and files[receipt]['sha256'] == item['receipt_sha256'],
                'Missing or changed participant completion receipt.')
        ready = metadata[receipt]
        require(ready['config_id'] == cid and ready['subject'] == data['bids_subject'][4:]
                and ready['status'] == 'postprocessing_complete_final_QC_pending' and ready['runs']
                and f's10/{cid}/pre_qc.json' in ready['evidence'], 'Invalid archived XCP-D completion receipt.')
        runs.extend((item['pair'], run_key(row), row['xcpd_status'], item['epi'], item['t1'])
                    for row in ready['runs'])
        for name, expected in ready['evidence'].items():
            rel = pair + '/' + checked(name)
            require(rel in files and files[rel]['sha256'] == expected, 'Incomplete or changed XCP-D evidence.')
            if name.endswith('/output_manifest.json'):
                for output, value in metadata[rel].items():
                    entry = rel.removesuffix('output_manifest.json') + 'derivatives/' + checked(output)
                    require(entry in files and files[entry]['sha256'] == value, 'Incomplete XCP-D derivative inventory.')
            if name.endswith('/execution.json') and rel in metadata:
                executions[item['pair'], Path(name).parent.parent.name] = metadata[rel]
            if name.endswith('/output_validation.json') and rel in metadata:
                validations[item['pair'], Path(name).parent.parent.name] = metadata[rel]
        config = metadata.get(stage + '/configuration.json')
        if config is not None:
            base = {k: v for k, v in config.items() if k != '_config_id'}
            require(cid == config['_config_id'] == config['run_id'] + '-' + config_digest(base)[:12]
                    and portable_policy(config) == policy, 'Archived XCP-D processing policy conflict.')
        else:
            require(post is None, 'Missing XCP-D configuration.')
    if post is not None:
        recorded = [(row['session'], row['run'], row['status'], str(row['epi_image_id']), str(row['t1_image_id']))
                    for row in post['sessions']]
        require(sorted(recorded) == sorted(runs), 'Step 5 participant runs differ from completion receipts.')
        pre = processing_record(data, metadata, 'Step04B') or {}
        inputs = {row['session']: row.get('software', {}) for row in pre.get('sessions', [])}
        for row in post['sessions']:
            software = row.get('software', {})
            for tool, details in inputs.get(row['session'], {}).items():
                require(software.get(tool) == details, 'Step 5 software differs from Step 4B evidence.')
            key = row['session'], row['run']
            execution = executions.get(key)
            if execution and 'docker' in execution and 'image' in execution:
                from support.start._subject_outputs import _software

                version = software.get('xcpd', {}).get('version')
                require(version == validations.get(key, {}).get('xcpd_version'),
                        'Archived XCP-D version differs from validation evidence.')
                if row['status'] == 'success':
                    require(version == policy['xcpd_version'], 'Archived XCP-D version differs from policy.')
                require(software.get('xcpd') == _software(execution, version),
                        'Step 5 software differs from the XCP-D execution record.')
    return policy


def check_policies(policies):
    """Verify compatibility even when the caller only checks the ZIPs."""
    known = [p for p in policies if p]
    require(all(p == known[0] for p in known), 'Cannot pool different processing or QC policies.')
    return policies[0] if policies and all(policies) else None


def publish(root, policies, subjects):
    """Keep historical or incomplete archives available without inventing processing receipts."""
    policy = check_policies(policies)
    if not policy:
        return 'storage_only'
    records = {}
    for subject, data in subjects.items():
        for item in data['review']:
            name = item['pair']
            require(re.fullmatch(r'EPII\d+T1I\d+', name) and name == f"EPII{item['epi']}T1I{item['t1']}",
                    'Invalid published Image ID session.')
            rel = f'results/{subject}/{name}'
            require(rel not in records, 'Duplicate reviewed pair.')
            records[rel] = item
    require(records and set(records) == {p.parent.relative_to(root / '03-imaging').as_posix()
            for p in (root / '03-imaging/results').glob('*/*/pair_metadata.json')}, 'Incomplete review inventory.')
    review = dict(policy=policy, pairs=records, mapping=digest(merge_receipt(root).with_name('bids_session_mapping.tsv')))
    path = root / '03-imaging/merged-review.json'
    path.write_bytes(encoded(review))
    return 'pending_review'


def relocated_fmriprep_report(pair, source):
    """A shared derivative report mirror points to the native report in the archived pair."""
    name = source['fmriprep_report']
    sub, ses = source['sub'], source['ses']
    report = sub + '.html'
    tail = name.rsplit('/fmriprep/', 1)[-1]
    require(tail in (report, f'logs/reports/{sub}/{ses}/{report}'), 'Unexpected fMRIPrep report identity.')
    path = pair / 'fmriprep' / report
    require(path.resolve() == path and path.is_file() and digest(path) == source['input_files'][name],
            'Archived fMRIPrep report missing or changed.')
    return str(path)


def subject_review(study, *, review_dir=None):
    """Check each participant against its own Step 4B and Step 5 records before joint QC."""
    from support.pipeline import _xcpd_review as xcpd
    from support.start._imaging import phase_checks, qc_pairs
    from support.start._step_paths import processing_subject, processing_subjects
    from support.start._subject_outputs import verified_subjects

    prepared = processing_subjects(study, 'Step04B')
    processed = processing_subjects(study, 'Step05')
    require(processed and processed.keys() <= prepared.keys(), 'Missing Step 4B participant records.')
    apps, identities, phases, sources, policies = {}, {}, {}, {}, []
    for ptid, folder in processed.items():
        with processing_subject(ptid):
            verified_subjects(prepared[ptid])
            verified_subjects(folder)
            app = xcpd.XcpdReview.completed_study(folder / 'xcpd.json')
            pairs = qc_pairs(folder, app)
            require(pairs and {pair.parent.name for pair in pairs} == {ptid}, 'Mismatched participant inventory.')
            checks = phase_checks(prepared[ptid], pairs)
            require(checks and not (checks.keys() & phases.keys()), 'Missing or duplicate participant phase evidence.')
            phases.update(checks)
            identities.update(pairs)
            policies.append(portable_policy(app.cfg))
            for pair in pairs:
                apps[pair] = app
                sources[pair] = app.config_id
    policy = check_policies(policies)
    ids = set(sources.values())
    config_id = next(iter(ids)) if len(ids) == 1 else 'joint-' + xcpd.digest(
        sorted((pair.parent.name, pair.name, cid) for pair, cid in sources.items()))[:16]

    class ParticipantReview(xcpd.XcpdReview):
        def pairs(self):
            return list(identities)

        def stage_dir(self, pair):
            return self.snapshots / pair.parent.name / pair.name

        def attempt_root(self, row):
            return apps[Path(row['source_pair'])].attempt_root(row)

        def merge(self, rows):
            pair = Path(rows[0]['source_pair'])
            require(all(Path(row['source_pair']) == pair for row in rows), 'Mixed participant review inputs.')
            app = apps[pair]
            original = [dict(row, config_id=app.config_id) for row in rows]
            return [dict(row, source_config_id=app.config_id, config_id=config_id) for row in app.merge(original)]

        def verify_final_output_files(self, row):
            apps[Path(row['source_pair'])].verify_final_output_files(row)

    joint = ParticipantReview.__new__(ParticipantReview)
    joint.root, joint.config_id, joint.cfg = study, config_id, policy
    joint.sources = sources
    if review_dir is not None:
        from support.start._study import settings

        joint.hub = review_dir / 'postprocessing' / config_id
        joint.snapshots = review_dir / 'participant-inputs' / config_id
        for path in (joint.hub, joint.snapshots):
            require(path.resolve() == path, 'Redirected review directory.')
            path.mkdir(parents=True, exist_ok=True)
        for pair, app in apps.items():
            source = app.stage_dir(pair)
            ready = xcpd.load(source / 'archive_ready.json')
            check_evidence(source.parents[1], ready)
            pre = xcpd.load(source / 'pre_qc.json')
            require(pre['config_id'] == app.config_id and pre['rows'], 'Inconsistent participant configuration.')
            rows = [dict(row, source_config_id=app.config_id, config_id=config_id) for row in pre['rows']]
            snapshot = joint.stage_dir(pair) / 'pre_qc.json'
            require(snapshot.resolve() == snapshot, 'Redirected review input.')
            snapshot.parent.mkdir(parents=True, exist_ok=True)
            settings(snapshot, dict(rows=rows, config_id=config_id))
    return joint, identities, phases


def open_review(folder, xcpd, *, review_dir=None):
    """Validate the relocated records and use the existing IQM and inclusion algorithms."""
    from support.start._study import PIPELINE
    from support.pipeline._session_mapping import mapped_scan

    root = folder.parent
    receipt = json.loads((merge_receipt(root)).read_text())
    require(receipt['imaging_review'] == 'pending_review', 'Storage-only archive. Use verified participant ZIPs with completed processing for Step 7.')
    path = folder / 'merged-review.json'
    require(digest(path) == receipt['review_sha256'], 'Merged review evidence changed.')
    review = json.loads(path.read_text())
    mapping = merged_mapping(root, review)
    xcpd.validate_qc_policy(review['policy'])
    origins = {item['source_config_id'] for item in review['pairs'].values()}
    config_id = next(iter(origins)) if len(origins) == 1 else 'merged-' + digest(path)[:16]
    require(re.fullmatch(r'[\w.-]+', config_id) and config_id not in ('.', '..'), 'Invalid review identity.')
    pairs, phases, stages = {}, {}, {}
    review_dir = review_dir or folder
    snapshots = review_dir / 'merged-inputs' / config_id
    hub = review_dir / 'postprocessing' / config_id
    require(hub.resolve() == hub and snapshots.resolve() == snapshots, 'Redirected cohort review folder.')
    for name, expected in receipt['files'].items():
        if name.startswith('archive-records/') and '/evidence/02-bids/binding/metadata/' in name:
            path = root / checked(name)
            require(path.resolve() == path and digest(path) == expected, 'Archived preparation evidence changed.')
        if name.startswith('03-imaging/results/') and (
                name.endswith('/pair_metadata.json') or ('/mriqc/' in name and name.endswith('.json'))):
            require(digest(root / checked(name)) == expected, 'Archived acquisition or MRIQC data changed.')
    # Build paths only after the staged merge has reached its final location.
    from support.start._study import settings
    for rel, item in review['pairs'].items():
        pair = folder / checked(rel)
        source_id = item['source_config_id']
        require(re.fullmatch(r'[\w.-]+', source_id) and source_id not in ('.', '..'), 'Invalid source configuration ID.')
        stage = pair / 's10' / source_id
        require(digest(stage / 'archive_ready.json') == item['receipt_sha256'], 'Completion receipt changed.')
        ready = xcpd.load(stage / 'archive_ready.json')
        check_evidence(pair, ready)
        meta = xcpd.load(pair / 'pair_metadata.json')
        sub, ses = 'sub-' + meta['subject'], 'ses-' + meta['execution_session_label']
        require(pair.name == meta['pair_id'] == item['pair'] and pair.parent.name == meta['ptid']
                and str(meta['epi_image_id']) == item['epi'] and str(meta['mt1_image_id']) == item['t1'],
                'Merged participant identity mismatch.')
        mapped_scan(mapping, sub, ses, item['epi'], meta['epi_date'], t1_id=item['t1'], t1_date=meta['mt1_date'])
        require(len(item['raw']) == 4, 'Incomplete raw binding.')
        for name, expected in item['raw'].items():
            require(name.startswith(f'bids/{sub}/{ses}/') and digest(root / checked(name)) == expected,
                    'Bound BIDS input changed.')
        phases[sub, ses] = item['epi'], item['t1'], item['phase']
        pairs[pair] = sub, ses
        stages[pair] = stage
        pre = xcpd.load(stage / 'pre_qc.json')
        require(pre['config_id'] == source_id and ready['config_id'] == source_id, 'Inconsistent source configuration.')
        rows = []
        for row in pre['rows']:
            require((row['sub'], row['ses'], row['config_id']) == (sub, ses, source_id), 'Run identity changed.')
            rows.append(dict(row, source_pair=str(pair), source_config_id=source_id, config_id=config_id))
        snapshot = snapshots / rel / 'pre_qc.json'
        require(snapshot.resolve() == snapshot, 'Redirected cohort review snapshot.')
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        settings(snapshot, dict(rows=rows, config_id=config_id))

    class JointReview(xcpd.XcpdReview):
        def pairs(self):
            return list(pairs)

        def stage_dir(self, pair):
            return snapshots / pair.relative_to(folder)

        def attempt_root(self, row):
            return stages[Path(row['source_pair'])] / 'runs' / xcpd.run_key(row)

        def merge(self, rows):
            merged = super().merge(rows)
            originals = {xcpd.key(row): row for row in rows}
            for row in merged:
                pair = Path(row['source_pair'])
                stage = stages[pair]
                source_id = stage.name
                require(row['config_id'] in (source_id, self.config_id), 'Different execution configuration.')
                row.update(config_id=self.config_id, source_config_id=source_id)
                if row.get('fmriprep_report'):
                    row['fmriprep_report'] = relocated_fmriprep_report(pair, originals[xcpd.key(row)])
                for k in ('xcpd_report', 'executive_summary', 'source_confounds_file', 'source_bold_file'):
                    if not row.get(k):
                        continue
                    name = str(row[k])
                    if '/s10/' in name:
                        row[k] = str(pair / 's10' / checked(name.rsplit('/s10/', 1)[1]))
                    elif '/fmriprep/' in name:
                        row[k] = str(pair / 'fmriprep' / checked(name.rsplit('/fmriprep/', 1)[1]))
            return merged

        def verify_final_output_files(self, row):
            original = copy(self)
            original.config_id = row['source_config_id']
            xcpd.XcpdReview.verify_final_output_files(original, row)

    app = JointReview.__new__(JointReview)
    app.root, app.config_id = folder, config_id
    app.cfg = dict(review['policy'], repo=str(PIPELINE))
    app.hub = hub
    app.hub.mkdir(parents=True, exist_ok=True)
    return app, pairs, phases


def merged_mapping(root, review=None):
    if review is None:
        path = root / '03-imaging/merged-review.json'
        receipt = json.loads((merge_receipt(root)).read_text())
        require(digest(path) == receipt['review_sha256'], 'Merged review evidence changed.')
        review = json.loads(path.read_text())
    mapping = merge_receipt(root).with_name('bids_session_mapping.tsv')
    require(digest(mapping) == review['mapping'], 'Merged session mapping changed.')
    return {(r['bids_subject_id'], r['bids_session_id']): r for r in read(mapping)}
