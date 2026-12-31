"""Verify participant identity, restore logical paths, and publish a new BIDS cohort."""
from contextlib import nullcontext
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path

from support.start._step_paths import merge_receipt
from support.pipeline._shared import write
from support.pipeline._participant_metadata import (MAPPING_IGNORE, VERIFICATION, mapping_path, session_identity,
                                                    step3_inventory, step3_selection, validate_participant,
                                                    write_subject)
from support.pipeline._scan_contract import MAPPING_FIELDS, image_id
from support.start._derivatives import report_index
from support.workflow._archive_batch import check_preprocessing
from support.workflow._archive_clinical import ClinicalInputs
from support.workflow._archive_inputs import merged_inputs, participant_inputs, validate_inputs
from support.workflow._archive_files import (INDEX, SHARED, SUBJECT_FORMAT, SUBJECT_FORMATS, archives, checked,
                                             destination, digest, encoded, key, require, stream, unpack)
from support.workflow._archive_subjects import validate_archive_participant, validate_sidecars
from support.workflow._study_archive import OPTIONAL_BIDS_FILES, check_pair, master, owner, ptid

PARTICIPANT_BATCH = 'metadata/batch_metadata.json'
SHARED_BATCH = 'evidence/batch_metadata.json'
VERIFICATION_RECORD = 'evidence/bids/' + VERIFICATION
DESCRIPTION = 'bids/dataset_description.json'


def records_root(batch, data):
    if data['format'] in SUBJECT_FORMATS:
        return Path('archive-records') / data['subject'] / batch.replace('batch-', 'source-')
    return Path('archive-records') / batch / data['subject']


def target(batch, data, name):
    subject = data['subject']
    path = Path(name)
    first = path.parts[0]
    records = records_root(batch, data)
    if first == 'evidence':
        return records / path
    if name == PARTICIPANT_BATCH:
        require(subject != SHARED, 'Unexpected participant batch metadata in shared ZIP.')
        return records / path
    if first == 'bids':
        if path.parts[1:2] == ('sourcedata',) or path.name.endswith('_mapping.json'):
            sub = data.get('bids_subject', '')
            require(subject != SHARED and name in (f'bids/sourcedata/{sub}.json', 'bids/' + mapping_path(sub).as_posix()),
                    'Mismatched BIDS participant mapping path.')
            return records / path
        if name == 'bids/dataset_description.json':
            return records / path
        if len(path.parts) == 2 and path.name in OPTIONAL_BIDS_FILES:
            # Older packages stored shared task metadata at the BIDS root.
            return records / 'evidence' / path
        require(len(path.parts) > 1, 'Invalid BIDS entry.')
        if subject == SHARED:
            require(not path.parts[1].startswith('sub-'), 'Participant data in shared ZIP.')
        else:
            require(path.parts[1] == data['bids_subject'], 'Mismatched BIDS subject path.')
    elif first == 'derivatives':
        require(len(path.parts) > 2, 'Invalid derivative path.')
        if path.parts[2:] in (('dataset_description.json',), ('logs', 'CITATION.md')):
            return records / path
        identity = owner(name)
        require(not identity or identity == subject, 'Mismatched derivative subject path.')
    elif first == 'original':
        require(subject != SHARED and path.parts[1:2] == (subject,), 'Mismatched original subject path.')
    elif first == '03-imaging':
        image_record = path.parts[1:2] == ('images',) and any(
            name == f"03-imaging/images/{row['epi_image_id']}.json" for row in data.get('pairs', []))
        require(subject != SHARED and (image_record or path.parts[1:3] == ('results', subject) or
                (path.parts[1:2] == ('analysis',) and subject in path.parts[2:])), 'Unexpected imaging entry.')
    else:
        raise ValueError(f'Unsupported participant payload: {name}')
    return path


class Cohort:
    def __init__(self, output, *, reprocess=False):
        self.output = output
        self.reprocess = reprocess
        self.inputs = []
        self.clinical = ClinicalInputs()
        self.complete_inputs = True
        self.subjects = {}
        self.images = {}
        self.epis = {}
        self.participants = {}
        self.source_records = {}
        self.batches = []
        self.metadata = {}
        self.paths = {}
        self.descriptions = {}
        self.profiles = []
        self.policies = []
        self.shared_sets = False
        self.links = {}
        self.report_indexes = {}

    def report_files(self, data):
        """Recognize only generated reports with a complete, session-specific mirror."""
        files = data['files']
        sub = data.get('bids_subject')
        if not sub:
            return set()
        sessions = {row['bids_session_id'] for row in data.get('pairs', [])}
        records = set()
        for tool in ('fmriprep', 'xcp_d'):
            base = f'derivatives/{tool}'
            index = f'{base}/{sub}.html'
            if index not in files:
                continue
            prefix = f'{base}/logs/reports/{sub}/'
            mirrors = {name.removeprefix(prefix): f['sha256'] for name, f in files.items() if name.startswith(prefix)}
            visits = {ses for ses in sessions if f'{ses}/{sub}.html' in mirrors}
            if not visits:
                continue
            require(files[index]['sha256'] == sha256(report_index(sub, visits)).hexdigest(),
                    f'Conflicting or incomplete report index: {index}')
            self.report_indexes.setdefault(index, set()).update(visits)
            records.add(index)
            for name, expected in mirrors.items():
                ses, _, rel = name.partition('/')
                if ses not in visits or not rel:
                    continue
                path = Path(rel)
                if (path.parts[0] == 'logs' or 'figures' in path.parts or path.suffix == '.html') and (
                        path.parts[:2] != (sub, ses) and path.parts[:2] != ('logs', 'reports')):
                    # These copies can differ between sessions. Preserve the original and its mirror.
                    self.report_copies.add((f'{base}/{rel}', expected))
        return records

    def install(self, batch, data, names, expected, src, *, progress=None):
        new = []
        if not self.reprocess and self.report_records is None:
            self.report_records = self.report_files(data)
        # Verify the same JSON identities in verify mode without extracting scan payloads.
        json_names = [name for name in names if name in (
                          PARTICIPANT_BATCH, SHARED_BATCH, DESCRIPTION, VERIFICATION_RECORD,
                          'evidence/Step03/subject.json', 'evidence/Step04B/subject.json', 'evidence/Step05/subject.json')
                      or (data['format'] in SUBJECT_FORMATS and name.startswith('03-imaging/results/')
                          and '/s10/' in name
                          and name.endswith(('/archive_ready.json', '/configuration.json', '/output_manifest.json')))
                      or (name.startswith(('bids/sourcedata/', 'bids/sub-', '03-imaging/images/'))
                          and name.endswith('.json'))]
        if json_names:
            require(data['files'][json_names[0]]['size'] <= 256 * 1024 * 1024, 'Archive metadata exceeds size limit.')
            raw = src.read()
            value = json.loads(raw)
            for name in json_names:
                self.metadata[name] = value
            src = BytesIO(raw)
        for name in names:
            rel = target(batch, data, name)
            if self.reprocess and not name.startswith('bids/') and name != 'evidence/Step03/subject.json':
                continue
            if not self.reprocess and (name in self.report_records or (name, expected) in self.report_copies):
                rel = records_root(batch, data) / name
            identity = key(rel.as_posix())
            if identity in self.paths:
                require(self.paths[identity] == (rel, expected), f'Conflicting shared file: {rel}')
                continue
            self.paths[identity] = rel, expected
            if self.output:
                new.append(self.output / rel)
        if not new:
            return stream(src, progress=progress)
        first = new[0]
        first.parent.mkdir(parents=True, exist_ok=True)
        with first.open('xb') as output:
            actual = stream(src, output, progress=progress)
        require(actual == expected, f'Checksum failed: {first.name}')
        for index, other in enumerate(new[1:], 2):
            if progress:
                progress.file('Restoring copy', other.relative_to(self.output), index, len(new),
                              data['files'][names[0]]['size'])
            other.parent.mkdir(parents=True, exist_ok=True)
            # A restored BIDS edit must never change a Step 2 input or another session.
            with first.open('rb') as source, other.open('xb') as output:
                require(stream(source, output, progress=progress) == expected, f'Copy failed: {other}')
        return actual

    def check_description(self, rel, description):
        def identity(info):
            return (info.get('DatasetType'), info['BIDSVersion'],
                    [(g['Name'], g.get('Version')) for g in info.get('GeneratedBy', [])])

        require(isinstance(description, dict) and description.get('Name') and description.get('BIDSVersion'),
                f'Incomplete description: {rel}')
        previous = self.descriptions.setdefault(rel, description)
        require(identity(description) == identity(previous), f'Incompatible BIDS versions or generators: {rel}')

    def register(self, batch, data):
        subject = data['subject']
        if DESCRIPTION in self.metadata:
            require(data['format'] != SUBJECT_FORMAT, 'Unexpected dataset description in participant archive.')
            self.check_description(DESCRIPTION, self.metadata[DESCRIPTION])
        if self.reprocess:
            require(subject != SHARED and data.get('step4a'),
                    f'Missing Step 4A evidence for {subject}. Pack the source batch again.')
        for name, link in data.get('links', {}).items():
            rel = target(batch, data, checked(name))
            source = Path(checked(link))
            require(owner(link) in (None, subject) and rel.parts[:2] == source.parts[:2]
                    and rel.parts[:1] == ('derivatives',)
                    and rel.parts[2:4] == ('logs', 'reports') and source.parts[2:3] != ('logs',)
                    and len(source.parts) >= 3 and (self.reprocess or self.links.setdefault(rel, source) == source),
                    'Invalid report mirror link.')
        if self.output:
            path = self.output / records_root(batch, data) / 'manifest.json'
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(encoded(data))
            for rel in data['files']:
                parts = Path(rel).parts
                if (not self.reprocess and len(parts) == 3 and parts[0] == 'derivatives'
                        and parts[-1] == 'dataset_description.json'):
                    self.check_description(rel, json.loads((path.parent / rel).read_text()))
        if subject == SHARED:
            if SHARED_BATCH in self.metadata:
                info = self.metadata[SHARED_BATCH]
                require(isinstance(info, dict) and info.get('BatchID'), 'Missing shared BatchID.')
            return
        sub = data['bids_subject']
        if sub:
            require(sub.startswith('sub-') and ptid(sub) == subject
                    and (data['format'] == SUBJECT_FORMAT or DESCRIPTION in data['files'])
                    and any(p.startswith('bids/' + sub + '/') for p in data['files']), 'Incomplete BIDS subject.')
        mapping_name = 'bids/' + mapping_path(sub).as_posix()
        legacy_name = f'bids/sourcedata/{sub}.json'
        require(not (mapping_name in self.metadata and legacy_name in self.metadata),
                'Multiple participant mapping layouts in the same archive.')
        if mapping_name not in self.metadata:
            mapping_name = legacy_name
        mapped = mapping_name in self.metadata
        standalone = data['format'] in SUBJECT_FORMATS
        if standalone:
            from support.workflow._archive_review import held_participant, participant_policy
            require(PARTICIPANT_BATCH not in self.metadata and 'processing' in data,
                    'Expected a self-contained participant profile.')
            info = data['processing']
            require(not data['review'] or mapped, 'Missing participant mapping for reviewed sessions.')
            self.profiles.append(info)
            policy = participant_policy(data, self.metadata)
            if not held_participant(data, self.metadata):
                self.policies.append(policy)
            self.clinical.register(data)
        elif PARTICIPANT_BATCH in self.metadata:
            info = self.metadata[PARTICIPANT_BATCH]
            require(isinstance(info, dict) and isinstance(info.get('BatchID'), str) and info['BatchID'].strip(),
                    'Missing participant BatchID.')
            self.batches.append(info)
        if 'evidence/Step03/subject.json' in self.metadata:
            require(mapped, 'Missing mapping for Step 3 participant evidence.')
        if mapped:
            require(standalone or PARTICIPANT_BATCH in self.metadata, 'Incomplete participant and batch metadata.')
            participant = self.metadata[mapping_name]
            hashes = {name: entry['sha256'] for name, entry in data['files'].items()}
            validate_archive_participant(data, participant, info, hashes)
            validate_sidecars(participant, self.metadata)
            if 'evidence/Step03/subject.json' in self.metadata:
                from support.pipeline._participant_metadata import selection_digest

                evidence = dict(self.metadata['evidence/Step03/subject.json'])
                require(evidence.pop('record_sha256', None) == selection_digest(evidence)
                        and evidence['subject'] == subject and evidence['step'] == 'Step03'
                        and evidence['version'] == 1, 'Invalid Step 3 participant evidence.')
                selection = step3_selection(evidence, participant, hashes[mapping_name])
                if selection and data['format'] == SUBJECT_FORMAT:
                    saved = data.get('step4a', {})
                    # Merge can re-key timing sources. The participant's scan
                    # identities, QC and ages must still match the source.
                    fields = ('ages', 'quality', 'images', 'epi', 'pairs') if saved.get('version') == 2 else selection
                    require(all(saved.get(k) == selection[k] for k in fields),
                            'Step 4A evidence differs from the Step 3 participant record.')
                if self.output:
                    self.source_records.setdefault(subject, (records_root(batch, data), mapping_name))
            if 'step4a' in data:
                validate_inputs(data['step4a'], participant, hashes[mapping_name], self.metadata)
                self.inputs.append((data['step4a'], tuple(participant['Sessions'])))
        elif 'step4a' in data:
            raise ValueError(f'Missing participant mapping for Step 4A: {subject}.')
        elif any(name.startswith('03-imaging/images/') for name in data['files']):
            raise ValueError(f'Missing participant mapping for Step 4B image records: {subject}.')
        if 'step4a' not in data and (sub or data['pairs']):
            self.complete_inputs = False
        previous = self.subjects.get(subject)
        if previous:
            require(mapped and subject in self.participants, f'Duplicate participant: {subject}. Missing mapping.')
            require(sub == previous['bids_subject'], 'Conflicting participant labels.')
        for image in data.get('images', []):
            iid = image_id(image['image_id'])
            identity = (subject, image['modality'].lower(), image['date'])
            require(self.images.setdefault(iid, identity) == identity, f'Conflicting Image ID: I{iid}')
        sessions = set()
        for row in data['pairs']:
            check_pair(row, subject, sub or row['bids_subject_id'])
            ses = row['bids_session_id']
            require(ses not in sessions, f'Duplicate session: {ses}')
            sessions.add(ses)
            for field in ('epi_image_id', 't1_image_id'):
                iid = image_id(row[field])
                identity = (subject, field.split('_')[0], row[field.replace('image_id', 'date')])
                require(self.images.setdefault(iid, identity) == identity, f'Conflicting Image ID: I{iid}')
                if field == 'epi_image_id':
                    require(self.epis.setdefault(iid, ses) == ses, f'Conflicting pair for EPI Image ID: I{iid}')
        # Keep each input manifest intact. The cohort inventory aggregates sessions only.
        if not previous:
            self.subjects[subject] = dict(data, pairs=self.pairs(data), review=list(data.get('review', [])))
            if mapped:
                self.participants[subject] = participant
        else:
            self.combine(subject, data, participant)

    @staticmethod
    def pairs(data):
        # The workbook must not inherit the first batch's participant status for subsequent visits.
        return [dict(row, status=row.get('status', data.get('status', 'unknown'))) for row in data['pairs']]

    def combine(self, subject, data, participant):
        combined = self.subjects[subject]
        mapping = self.participants[subject]
        sessions = {s['SessionID']: s for s in mapping['Sessions']}
        pairs = {row['bids_session_id']: row for row in combined['pairs']}
        reviews = {r['pair']: r for r in combined['review']}
        incoming = {r['pair']: r for r in data.get('review', [])}
        for row in self.pairs(data):
            ses = row['bids_session_id']
            pair = ses.removeprefix('ses-')
            if ses in pairs:
                if self.reprocess:
                    continue
                require(row == pairs[ses] and incoming.get(pair) == reviews.get(pair),
                        f'Conflicting session records: {ses}')
            else:
                combined['pairs'].append(row)
                if pair in incoming:
                    combined['review'].append(incoming[pair])
        for session in participant['Sessions']:
            ses = session['SessionID']
            if ses in sessions:
                # The first batch supplies the canonical visit. All source mappings remain in archive-records.
                require(session_identity(session) == session_identity(sessions[ses]),
                        f'Conflicting session metadata: {ses}')
            else:
                mapping['Sessions'].append(session)
        validate_participant(mapping)

    def consume(self, inputs, *, events=None):
        rich = events is not None and events.console is not None
        if rich:
            events.emit('work', 'Checking archive inventories and checksums')
        batches = []
        for source in inputs:
            if self.reprocess:
                require(source.is_file(), 'Use individual participant ZIP files with --reprocess.')
            batches.append((source, archives(source)))
        total = sum(len(paths) for _, paths in batches)
        completed = 0
        phase = 'merge' if self.output else 'verify'
        for number, (source, paths) in enumerate(batches, 1):
            batch = f'batch-{number:04d}'
            participants = []
            shared = None
            standalone = []
            batch_info = {}
            descriptions, mappings = {}, {}
            verification = None
            self.report_copies = set()
            for path in paths:
                self.metadata = {}
                self.report_records = None
                progress = events.console.begin_zip(path.stem, path, completed, total) if rich else None
                data = unpack(path, lambda m, names, h, src: self.install(batch, m, names, h, src, progress=progress),
                              progress=progress, restoring=bool(self.output))
                if progress:
                    progress.stage('Checking scan identities and registering records')
                self.register(batch, data)
                standalone.append(data['format'] in SUBJECT_FORMATS)
                if data['subject'] == SHARED:
                    shared = data
                    shared_info = data['files'].get(SHARED_BATCH, {}).get('sha256')
                    verification = self.metadata.get(VERIFICATION_RECORD)
                else:
                    participants.append(data['subject'])
                    batch_info[data['subject']] = data['files'].get(PARTICIPANT_BATCH, {}).get('sha256')
                    sub = data['bids_subject']
                    if sub:
                        description = self.metadata.get(DESCRIPTION, {})
                        descriptions[sub] = description.get('ADNIVerificationSHA256')
                        mapping = 'bids/' + mapping_path(sub).as_posix()
                        if mapping in data['files']:
                            mappings[sub] = data['files'][mapping]['sha256']
                    if data.get('bids_only'):
                        require(sub in mappings and (data['format'] == SUBJECT_FORMAT or descriptions[sub]
                                                     or 'evidence/Step03/subject.json' in self.metadata),
                                'Missing verification for BIDS-only archive.')
                    if 'step4a' in data and descriptions.get(sub):
                        require(data['step4a'].get('verification_sha256') == descriptions[sub],
                                f'Step 4A evidence differs from the dataset description: {sub}.')
                completed += 1
                if rich:
                    events.emit(phase, 'Checking ZIPs', completed=completed, total=total)
                else:
                    print(f'Verified {path.name} ({len(data["files"])} paths)', flush=True)
            if rich:
                events.emit('work', 'Checking participant inventories and dataset descriptions')
            require(all(standalone) or not any(standalone), 'Do not mix legacy sets with standalone ZIPs.')
            if shared:
                self.shared_sets = True
                require(sorted(participants) == shared['subjects'], 'Shared and participant inventories disagree.')
                if VERIFICATION_RECORD in shared['files'] or any(value is not None for value in descriptions.values()):
                    digest_value = shared['files'].get(VERIFICATION_RECORD, {}).get('sha256')
                    require(digest_value and descriptions and all(h == digest_value for h in descriptions.values()),
                            'BIDS descriptions disagree with the shared verification record.')
                    require(isinstance(verification, dict) and verification.get('version') in (1, 2)
                            and mappings.keys() == descriptions.keys() and verification.get('mappings') == mappings,
                            'Participant mappings disagree with the shared verification record.')
                if source.is_dir():
                    index = json.loads((source / INDEX).read_text())
                    require(index.get('batch_sha256') == shared_info, 'Indexed and shared batch metadata disagree.')
                require(all(value == shared_info for value in batch_info.values()),
                        'Shared and participant batch metadata disagree.')
            if not any(standalone):
                self.policies.append(shared.get('policy') if shared else None)
        if rich:
            events.emit('work', 'Checking preprocessing settings and review compatibility')
        require(self.subjects, 'No participants to process.')
        if not self.reprocess:
            check_preprocessing([*self.batches, *self.profiles])
        if self.profiles and self.shared_sets:
            require(not self.inputs or self.complete_inputs,
                    'Repack legacy archives with verified selection evidence before combining them with new ZIPs.')
        require(all(key(name) not in self.paths for name in self.report_indexes),
                'Conflicting derivative participant report index.')
        if not self.output:
            from support.workflow._archive_review import check_policies
            check_policies(self.policies)
        return completed

    def publish(self, *, events=None):
        rich = events is not None and events.console is not None
        if rich:
            events.emit('work', 'Rebuilding report links and derivative descriptions')
        root = self.output
        for name, sessions in self.report_indexes.items():
            path = root / name
            content = report_index(path.stem, sessions)
            with path.open('xb') as report:
                report.write(content)
            self.paths[key(name)] = Path(name), sha256(content).hexdigest()
        for path, source in self.links.items():
            require((root / source).is_dir() and not (root / source).is_symlink(), 'Missing report link target.')
            dest = root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.symlink_to(os.path.relpath(root / source, dest.parent), target_is_directory=True)
        subjects = [self.subjects[k] for k in sorted(self.subjects)]
        bids_count = sum(bool(data['bids_subject']) for data in subjects)
        for rel, info in self.descriptions.items():
            if rel == DESCRIPTION:
                continue  # Pre-v3 archives keep their source description only as provenance.
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            info = dict(info, DatasetType='derivative')
            info.pop('DatasetLinks', None)
            info.pop('ADNIVerificationSHA256', None)
            if bids_count:
                info['DatasetLinks'] = {'raw': '../../bids'}
                if path.parent.name == 'xcp_d' and (root / 'derivatives/fmriprep').is_dir():
                    info['DatasetLinks']['preprocessed'] = '../fmriprep'
            path.write_bytes(encoded(info))
        if bids_count:
            if rich:
                events.emit('work', 'Rebuilding BIDS metadata and participant mappings')
            self.publish_bids()
        if self.reprocess:
            return
        if rich:
            events.emit('work', 'Writing session mappings and processing workbook')
        rows = [{k: row.get(k, '') for k in MAPPING_FIELDS} for data in subjects for row in data['pairs']]
        write(root / 'bids_session_mapping.tsv', rows, MAPPING_FIELDS)
        master(root, subjects)
        from support.workflow._archive_review import publish
        if rich:
            events.emit('work', 'Combining review evidence and clinical records')
        review = publish(root, self.policies, self.subjects)
        receipt = dict(participants=len(subjects), bids_participants=bids_count, pairs=len(rows), imaging_review=review,
                       files={path.as_posix(): h for path, h in self.paths.values()})
        if self.clinical.records and not self.clinical.missing and not self.shared_sets:
            receipt['files'].update(self.clinical.publish(root))
        elif self.clinical.records:
            message = 'Some ZIPs lack clinical tables. Provide the full reviewed tables for Step 7.'
            if events is not None and events.console is not None:
                events.emit('warning', message)
            else:
                print(message)
        if review == 'pending_review':
            receipt['review_sha256'] = digest(root / '03-imaging/merged-review.json')
        from support.workflow._review_records import write_records

        if rich:
            events.emit('work', 'Writing participant records and merge receipt')
        write_records(root / 'archive-records', 'Step06', 'merge',
                      {data['subject']: dict(pairs=data['pairs'], status=data['status'],
                                             review=data['review'], processing=data.get('processing', {}))
                       for data in subjects})
        (root / 'archive-merge.json').write_bytes(encoded(receipt))
        if events is not None and events.console is not None:
            if review == 'storage_only':
                events.emit('warning', 'Storage only · No complete imaging review evidence')
            else:
                events.emit('check', '✓ Imaging records prepared for cohort review')
        else:
            print(f'{bids_count} BIDS participants, {len(rows)} mapped pairs. Imaging review: {review}')

    def publish_bids(self):
        dataset = self.output / 'bids'
        dataset.mkdir(parents=True, exist_ok=True)
        mappings = {}
        ignore = MAPPING_IGNORE
        for subject, participant in self.participants.items():
            sub = participant['BIDSSubjectID']
            rel = Path('bids') / mapping_path(sub)
            path = self.output / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            content = encoded(participant)
            if subject in self.source_records:
                records, name = self.source_records[subject]
                source = self.output / records
                original = (source / name).read_bytes()
                # A participant snapshot pins the exact mapping bytes. A union of
                # visits has a new mapping and keeps every source in archive-records.
                if json.loads(original) == participant:
                    content = original
                    snapshot = rel.parent / 'subject.json'
                    (self.output / snapshot).write_bytes((source / 'evidence/Step03/subject.json').read_bytes())
                    self.paths[key(snapshot.as_posix())] = snapshot, digest(self.output / snapshot)
                    ignore = MAPPING_IGNORE + 'sub-*/subject.json\n'
            path.write_bytes(content)
            mappings[sub] = digest(path)
            self.paths[key(rel.as_posix())] = rel, mappings[sub]
        info = dict(Name='Merged ADNI study', BIDSVersion='1.10.0', DatasetType='raw',
                    GeneratedBy=[{'Name': 'ADNI participant archive merge'}])
        if self.complete_inputs and self.inputs and (not self.shared_sets or self.profiles):
            record = dataset / VERIFICATION
            merged = merged_inputs(self.inputs, mappings)
            record.write_bytes(encoded(merged))
            fingerprint = digest(record)
            info['ADNIVerificationSHA256'] = fingerprint
            # Combined visits need a new participant snapshot so they can be
            # backed up again without any root files or the original ZIPs.
            for subject, participant in self.participants.items():
                sub = participant['BIDSSubjectID']
                snapshot = Path('bids') / sub / 'subject.json'
                if (self.output / snapshot).exists():
                    continue
                selection = dict(version=2, **participant_inputs(merged, participant))
                write_subject(dataset / sub, 'Step03', subject, mapping_sha256=mappings[sub],
                              sessions=participant['Sessions'], selection=selection, dataset_description=info,
                              files_sha256=step3_inventory(participant, mappings[sub]))
                self.paths[key(snapshot.as_posix())] = snapshot, digest(self.output / snapshot)
                ignore = MAPPING_IGNORE + 'sub-*/subject.json\n'
            ignore += VERIFICATION + '\n'
            self.paths[key('bids/' + VERIFICATION)] = Path('bids') / VERIFICATION, fingerprint
        elif self.reprocess:
            raise ValueError('Missing participant records for reprocessing.')
        description = self.output / DESCRIPTION
        description.write_bytes(encoded(info))
        self.paths[key(DESCRIPTION)] = Path(DESCRIPTION), digest(description)
        if not mappings:
            return
        (dataset / '.bidsignore').write_text(ignore)
        self.paths[key('bids/.bidsignore')] = Path('bids/.bidsignore'), digest(dataset / '.bidsignore')
        readme = dataset / 'README'
        if not readme.exists():
            readme.write_text('Each session contains a resting BOLD and T1w pair. See each participant’s '
                              'mapping JSON for the original batch, scan IDs and dates.\n')
            self.paths[key('bids/README')] = Path('bids/README'), digest(readme)


def process(inputs, output=None, *, reprocess=False, events=None):
    with destination(output, inputs) if output else nullcontext() as stage:
        cohort = Cohort(stage, reprocess=reprocess)
        count = cohort.consume(inputs, events=events)
        if stage:
            cohort.publish(events=events)
            if events is not None and events.console is not None:
                events.emit('work', 'Publishing restored study' if reprocess else 'Publishing merged cohort')
    if events is not None and events.console is not None:
        record = None
        message = '✓ Archive integrity and participant identities verified'
        if output:
            root = output.expanduser().resolve()
            record = root / 'bids' / VERIFICATION if reprocess else merge_receipt(root)
            message = '✓ Reprocessing study prepared' if reprocess else '✓ Merged cohort and records saved'
        events.emit('verified', message, participants=len(cohort.subjects), archives=count,
                    pairs=sum(len(data['pairs']) for data in cohort.subjects.values()),
                    receipt=str(record) if record else None)
        return
    print(f'{"Merged" if output else "Verified"} {len(cohort.subjects)} participants' +
          (f' into {output}' if output else ''))
