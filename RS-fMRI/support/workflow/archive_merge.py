"""Verify participant identity, restore logical paths, and publish a new BIDS cohort."""
from importlib import import_module
import sys
from pathlib import Path
from contextlib import nullcontext
import json
import os

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from _shared import write
_selection_identity = import_module('01-selection.code.image_selection.01_05_selection_identity')
MAPPING_FIELDS = _selection_identity.MAPPING_FIELDS
image_id = _selection_identity.image_id
from archive_files import SHARED, archives, checked, destination, digest, encoded, key, require, stream, unpack
from study_archive import check_pair, master, owner, ptid


def target(batch, data, name):
    subject = data['subject']
    path = Path(name)
    first = path.parts[0]
    records = Path('archive-records') / batch / subject
    if first == 'evidence':
        return records / path
    if first == 'bids':
        if name == 'bids/dataset_description.json':
            return records / path
        require(len(path.parts) > 1 and path.parts[1] != 'participants.tsv', 'Invalid BIDS entry.')
        if subject == SHARED:
            require(not path.parts[1].startswith('sub-'), 'Participant data in shared ZIP.')
        else:
            require(path.parts[1] == data['bids_subject'], 'Mismatched BIDS subject path.')
    elif first == 'derivatives':
        require(len(path.parts) > 2, 'Invalid derivative path.')
        if path.parts[2:] == ('dataset_description.json',):
            return records / path
        identity = owner(name)
        require(not identity or identity == subject, 'Mismatched derivative subject path.')
    elif first == 'original':
        require(subject != SHARED and path.parts[1:2] == (subject,), 'Mismatched original subject path.')
    elif first == '03-imaging':
        require(subject != SHARED and (path.parts[1:3] == ('results', subject) or
                (path.parts[1:2] == ('analysis',) and subject in path.parts[2:])), 'Unexpected imaging entry.')
    else:
        raise ValueError(f'Unsupported participant payload: {name}')
    return path


class Cohort:
    def __init__(self, output):
        self.output = output
        self.subjects = {}
        self.images = {}
        self.paths = {}
        self.descriptions = {}
        self.groups = []
        self.links = {}

    def install(self, batch, data, names, expected, src):
        new = []
        for name in names:
            rel = target(batch, data, name)
            identity = key(rel.as_posix())
            if identity in self.paths:
                require(self.paths[identity] == (rel, expected), f'Conflicting shared file: {rel}')
                continue
            self.paths[identity] = rel, expected
            if self.output:
                new.append(self.output / rel)
        if not new:
            return stream(src)
        first = new[0]
        first.parent.mkdir(parents=True, exist_ok=True)
        with first.open('xb') as output:
            actual = stream(src, output)
        require(actual == expected, f'Checksum failed: {first.name}')
        for other in new[1:]:
            other.parent.mkdir(parents=True, exist_ok=True)
            # Recreate duplicate paths without overwriting any pre-existing file.
            try:
                os.link(first, other)
            except OSError:
                with first.open('rb') as source, other.open('xb') as output:
                    require(stream(source, output) == expected, f'Copy failed: {other}')
        return actual

    def register(self, batch, data):
        subject = data['subject']
        for name, link in data.get('links', {}).items():
            rel = target(batch, data, checked(name))
            source = Path(checked(link))
            require(rel.parts[:2] == source.parts[:2] and rel.parts[:1] == ('derivatives',)
                    and rel.parts[2:4] == ('logs', 'reports') and source.parts[2:3] != ('logs',)
                    and len(source.parts) >= 3 and rel not in self.links, 'Invalid report mirror link.')
            self.links[rel] = source
        if self.output:
            path = self.output / 'archive-records' / batch / subject / 'manifest.json'
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(encoded(data))
            for rel in data['files']:
                parts = Path(rel).parts
                if rel == 'bids/dataset_description.json' or (
                        len(parts) == 3 and parts[0] == 'derivatives' and parts[-1] == 'dataset_description.json'):
                    desc = json.loads((path.parent / rel).read_text())
                    require(desc.get('Name') and desc.get('BIDSVersion'), f'Incomplete description: {rel}')
                    previous = self.descriptions.setdefault(rel, desc)
                    def identity(info):
                        return (info.get('DatasetType'), info['BIDSVersion'],
                                [(g['Name'], g.get('Version')) for g in info.get('GeneratedBy', [])])
                    require(identity(desc) == identity(previous), f'Incompatible BIDS versions or generators: {rel}')
        if subject == SHARED:
            return
        require(subject not in self.subjects, f'Duplicate participant: {subject}. Pack all visits together.')
        sub = data['bids_subject']
        if sub:
            require(sub.startswith('sub-') and ptid(sub) == subject and 'bids/dataset_description.json' in data['files']
                    and any(p.startswith('bids/' + sub + '/') for p in data['files']), 'Incomplete BIDS subject.')
            require(data['participant'].get('participant_id', sub) == sub, 'Participant table mismatch.')
        sessions = set()
        for row in data['pairs']:
            check_pair(row, subject, sub or row['bids_subject_id'])
            ses = row['bids_session_id']
            require(ses not in sessions, f'Duplicate session: {ses}')
            sessions.add(ses)
            for field in ('epi_image_id', 't1_image_id'):
                iid = image_id(row[field])
                identity = (subject, field, row[field.replace('image_id', 'date')])
                old = self.images.setdefault(iid, identity)
                require(old == identity and (field != 'epi_image_id' or iid not in self.epis),
                        f'Conflicting or duplicate Image ID: I{iid}')
                if field == 'epi_image_id':
                    self.epis.add(iid)
        self.subjects[subject] = data

    def consume(self, inputs):
        self.epis = set()
        for number, source in enumerate(inputs, 1):
            batch = f'batch-{number:04d}'
            participants = []
            shared = None
            for path in archives(source):
                data = unpack(path, lambda m, names, h, src: self.install(batch, m, names, h, src))
                self.register(batch, data)
                if data['subject'] == SHARED:
                    shared = data
                else:
                    participants.append(data['subject'])
                print(f'Verified {path.name} ({len(data["files"])} paths)', flush=True)
            if shared:
                require(sorted(participants) == shared['subjects'], 'Shared and participant inventories disagree.')
            self.groups.append((shared, participants))
        require(self.subjects, 'No participants to process.')

    def publish(self):
        root = self.output
        for path, source in self.links.items():
            require((root / source).is_dir() and not (root / source).is_symlink(), 'Missing report link target.')
            dest = root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.symlink_to(os.path.relpath(root / source, dest.parent), target_is_directory=True)
        subjects = [self.subjects[k] for k in sorted(self.subjects)]
        parts = [data['participant'] or {'participant_id': data['bids_subject']} for data in subjects if data['bids_subject']]
        for rel, info in self.descriptions.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            info = dict(info, Name='Merged ADNI study' if rel.startswith('bids/') else info['Name'])
            info.pop('DatasetLinks', None)
            if rel.startswith('derivatives/'):
                info['DatasetType'] = 'derivative'
                if parts:
                    info['DatasetLinks'] = {'raw': '../../bids'}
                    if path.parent.name == 'xcp_d' and (root / 'derivatives/fmriprep').is_dir():
                        info['DatasetLinks']['preprocessed'] = '../fmriprep'
            path.write_bytes(encoded(info))
        if parts:
            columns = ['participant_id', *sorted({k for row in parts for k in row} - {'participant_id'})]
            write(root / 'bids/participants.tsv', [{k: row.get(k) or 'n/a' for k in columns} for row in parts], columns)
        metadata = root / 'metadata'
        metadata.mkdir()
        rows = [{k: row.get(k, '') for k in MAPPING_FIELDS} for data in subjects for row in data['pairs']]
        write(metadata / 'bids_session_mapping.tsv', rows, MAPPING_FIELDS)
        master(root, subjects)
        from archive_review import publish
        review = publish(root, self.groups, self.subjects)
        receipt = dict(participants=len(subjects), bids_participants=len(parts), pairs=len(rows), imaging_review=review,
                       files={path.as_posix(): h for path, h in self.paths.values()})
        if review == 'pending_review':
            receipt['review_sha256'] = digest(root / '03-imaging/merged-review.json')
        (metadata / 'archive-merge.json').write_bytes(encoded(receipt))
        print(f'{len(parts)} BIDS participants, {len(rows)} mapped pairs. Imaging review: {review}')


def process(inputs, output=None):
    with destination(output, inputs) if output else nullcontext() as stage:
        cohort = Cohort(stage)
        cohort.consume(inputs)
        if stage:
            cohort.publish()
    print(f'{"Merged" if output else "Verified"} {len(cohort.subjects)} participants' +
          (f' into {output}' if output else ''))
