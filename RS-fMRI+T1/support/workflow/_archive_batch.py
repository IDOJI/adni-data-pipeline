"""Keep portable per-participant identities and one processing profile per batch."""
from datetime import date
import json

import yaml

from support.pipeline._participant_metadata import VERIFICATION, mapping_files, mapping_path, read_participant, verification_record
from support.workflow._archive_files import digest, encoded, require
from support.workflow._archive_subjects import validate_archive_participant, validate_sidecars


def load_mapping(dataset, people):
    """Resolve acquisition names even when the study started with Step 2 files."""
    folder = dataset / 'sourcedata'
    receipt = folder / 'conversion/conversion.json'
    conversion = json.loads(receipt.read_text()) if receipt.is_file() else {}
    signed = conversion.get('participant_hashes', {})
    description = dataset / 'dataset_description.json'
    if (dataset / VERIFICATION).is_file() or (description.is_file() and
            'ADNIVerificationSHA256' in json.loads(description.read_text())):
        signed = verification_record(dataset)['mappings']
    paths = {path.stem.removesuffix('_mapping'): path for path in mapping_files(dataset)}
    subjects = {b.meta['bids_subject']: b for b in people.values() if b.meta['bids_subject']}
    if signed or conversion.get('sidecar_fields_version') == 2:
        require(signed and signed.keys() == paths.keys() == subjects.keys(),
                'Participant mappings differ from the Step 3 conversion.')
    if paths:
        require(paths.keys() == subjects.keys(), 'Missing or extra participant mapping.')
    for sub, path in paths.items():
        require(path.resolve() == path and path.is_file(), 'Redirected participant mapping.')
        fingerprint = digest(path)
        if signed:
            require(signed[sub] == fingerprint, 'Step 3 participant mapping changed.')
        participant = read_participant(path)
        bundle = subjects[sub]
        require(participant['BIDSSubjectID'] == sub, 'Participant mapping filename mismatch.')
        name = 'bids/' + path.relative_to(dataset).as_posix()
        bundle.add(name, path)
        bundle.expected[name] = fingerprint
        if not bundle.meta['pairs']:
            for session in participant['Sessions']:
                epi, t1 = session['FMRI'], session['T1']
                delta = date.fromisoformat(t1['StudyDate']) - date.fromisoformat(epi['StudyDate'])
                bundle.meta['pairs'].append(dict(
                    subject_id=participant['SubjectID'], bids_subject_id=sub, bids_session_id=session['SessionID'],
                    epi_image_id='I' + epi['ImageID'], t1_image_id='I' + t1['ImageID'],
                    epi_date=epi['StudyDate'], t1_date=t1['StudyDate'], interval_days=str(delta.days),
                    epi_visit='', t1_visit=''))
        if conversion.get('participant_hashes'):
            require(all(s['BatchID'] == conversion['batch_id'] for s in participant['Sessions']),
                    'Step 3 batch identity changed.')


def bind_files(bundle, participant, batch):
    """Check identity now and verify each expected digest as the ZIP is written."""
    sidecars = {}
    for session in participant['Sessions']:
        for role in ('FMRI', 'T1'):
            scan = session[role]
            for prefix, stem, field in [('original/', 'OriginalStem', 'OriginalJSONSHA256'),
                                        ('bids/', 'BIDSStem', 'BIDSJSONSHA256')]:
                if prefix == 'original/' and bundle.meta.get('bids_only'):
                    continue
                base = prefix + scan[stem]
                for extension, key in [('.json', field), ('.nii.gz', 'NiftiSHA256')]:
                    name = base + extension
                    require(name in bundle.files and bundle.expected.setdefault(name, scan[key]) == scan[key],
                            f'Missing or changed participant input: {name}')
            name = 'bids/' + scan['BIDSStem'] + '.json'
            sidecars[name] = json.loads(bundle.files[name][0].read_text())
    for name, (path, _) in bundle.files.items():
        if name.startswith('03-imaging/images/'):
            sidecars[name] = json.loads(path.read_text())
    validate_sidecars(participant, sidecars)
    validate_archive_participant(bundle.meta, participant, batch, {k: bundle.expected.get(k) for k in bundle.files})


def record_versions(versions, additions):
    for tool, version in additions.items():
        require(versions.setdefault(tool, version) == version, f'Different versions of {tool} in one batch.')


def check_preprocessing(batches):
    """Compare scientific settings across hosts while allowing different paths and memory limits."""
    known = {}
    for batch in batches:
        prep = batch.get('ProcessingSettings', {}).get('Preprocessing', {})
        settings = {k: v for k, v in prep.items() if k not in ('resources', 'work_revision')}
        if 'omp_nthreads' in prep.get('resources', {}):
            settings['omp_nthreads'] = prep['resources']['omp_nthreads']
        settings.update({'Software.' + k: v for k, v in batch.get('Software', {}).items()})
        for key, value in settings.items():
            require(known.setdefault(key, value) == value,
                    f'Incompatible processing settings for {key} in batch {batch["BatchID"]}.')


def add_batch(stage, root, imaging, people, shared):
    """Record the software that actually processed these scans, with no guessed versions."""
    participants, ids, commits, dates, software = {}, set(), set(), set(), {}
    resolved = {}
    for subject, bundle in people.items():
        sub = bundle.meta['bids_subject']
        name = 'bids/' + mapping_path(sub).as_posix()
        if name not in bundle.files:
            name = f'bids/sourcedata/{sub}.json'
        if name in bundle.files:
            participant = json.loads(bundle.files[name][0].read_text())
            participants[subject] = participant
            ids.update(s['BatchID'] for s in participant['Sessions'])
        record_versions(software, bundle.meta['versions'])
        for path in (imaging / 'results' / subject).glob('*/pair_metadata.json'):
            identities = json.loads(path.read_text()).get('execution_identity', {})
            for tool, identity in identities.items():
                image = identity.get('image', {}).get('resolved')
                if image:
                    record_versions(resolved, {tool: image})
                if identity.get('started_at'):
                    dates.add(identity['started_at'][:10])
        for item in bundle.meta.get('review', []):
            path = imaging / 'results' / subject / item['pair'] / 's10' / item['source_config_id'] / 'provenance.json'
            if path.is_file():
                commit = json.loads(path.read_text()).get('repo_commit')
                if commit:
                    commits.add(commit)
    require(len(ids) <= 1, 'Pack one BatchID at a time.')
    prep_path = imaging / 'preprocessing.yaml'
    prep = yaml.safe_load(prep_path.read_text()) if prep_path.is_file() else {}
    settings = {key: prep[key] for key in ('images', 'output_spaces', 'random_seed', 'seed_policy',
                'work_revision', 'resources', 'fmriprep_args', 'mriqc_args') if key in prep}
    if resolved:
        settings['resolved_images'] = resolved
    policy = shared.meta.get('policy', {})
    if policy.get('xcpd_version'):
        record_versions(software, {'XCP-D': policy['xcpd_version']})
    batch = dict(BatchID=next(iter(ids), root.name), PipelineCommits=sorted(commits), ProcessingDates=sorted(dates),
                 Software=software, ProcessingSettings=dict(Preprocessing=settings, XCPD=policy),
                 Templates=settings.get('output_spaces', []), Atlases=policy.get('atlases', []),
                 RandomSeed=policy.get('random_seed', settings.get('random_seed')))
    path = stage / 'batch_metadata.json'
    path.write_bytes(encoded(batch))
    shared.add('evidence/batch_metadata.json', path)
    for subject, bundle in people.items():
        if subject in participants:
            bind_files(bundle, participants[subject], batch)
        bundle.add('metadata/batch_metadata.json', path)
