"""Opt-in participant-scoped clinical inputs for portable archives."""
import csv
from collections import defaultdict
from hashlib import sha256
from io import StringIO
from pathlib import Path
import json

from support.pipeline._clinical_identity import confirmed_absence, ptid_from_sub, rid, st_fields
from support.pipeline._scan_contract import image_id, participant, scan_date
from support.pipeline._shared import sha, snapshot, unchanged
from support.start._step_paths import study_folders
from support.workflow._archive_files import require

REQUIRED = {'DXSUM.csv': ('DIAGNOSIS', 'EXAMDATE', 'PHASE'), 'PTDEMOG.csv': ('VISDATE',),
            'confirmed-st-absence.csv': ()}
OPTIONAL = ('DM.csv', 'ADSL.csv', 'APOERES.csv')
ST = 'confirmed-st-absence.csv'
IDS = ('PTID', 'Subject_ID', 'ParticipantID')
RIDS = ('RID', 'SUBJID')



def encode(fields, rows):
    stream = StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode('utf-8')


def table(path, required=()):
    with path.open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        require(fields and len(set(fields)) == len(fields) and all(fields)
                and set(required) <= set(fields), f'Invalid clinical headers: {path.name}')
        rows = list(reader)
        require(all(None not in row and all(value is not None for value in row.values()) for row in rows),
                f'Malformed clinical table: {path.name}')
    return fields, rows


def row_identity(row):
    """Check every populated alias, then reuse the Step 7 RID parser."""
    persons = {ptid_from_sub(row[k]) for k in IDS if row.get(k)}
    require(len(persons) <= 1, 'Conflicting clinical participant identities.')
    numbers = set()
    for key in RIDS:
        value = str(row.get(key) or '').strip()
        if value:
            require(value.isdecimal(), 'Invalid clinical RID.')
            numbers.add(int(value))
    require(len(numbers) <= 1, 'Conflicting clinical RID aliases.')
    number = rid(row)
    return next(iter(persons), None), number


def row_key(row):
    return json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(',', ':'))


def record(fields, rows, source_hash):
    rows = sorted(rows, key=row_key)
    return dict(fields=fields, rows=rows, sha256=sha256(encode(fields, rows)).hexdigest(),
                source_sha256=source_hash)


def scan_inventory(data):
    ptid = participant(data['subject'])
    scans = {}
    for row in data.get('pairs', []):
        require(row['subject_id'] == ptid, 'Clinical pair participant differs from archive.')
        iid = image_id(row['epi_image_id'])
        value = scan_date(row['epi_date'])
        require(iid not in scans or scans[iid] == value, 'Conflicting clinical EPI identity.')
        scans[iid] = value
    return ptid, scans


def st_identity(row, fields):
    native = 'EPI_IMAGE_ID' in fields
    iid = image_id(row['EPI_IMAGE_ID' if native else 'IMAGE_ID'])
    return participant(row['PTID']), iid, scan_date(row['MRI_STUDY_DATE'])


def validate_st(fields, rows):
    native = 'EPI_IMAGE_ID' in fields
    require(set(st_fields(native)) <= set(fields), 'Invalid ST absence headers.')
    seen = {}
    for row in rows:
        person, iid, day = st_identity(row, fields)
        require(seen.setdefault(iid, (person, day)) == (person, day), 'Conflicting identities in exclusion ledger.')
        require(confirmed_absence(row, native) and row.get('MODALITY', 'EPI') == 'EPI',
                'Invalid ST absence evidence.')


def add_clinical(study, people):
    """Read the prepared study inputs once; each manifest receives its own rows only."""
    folders = study_folders(Path(study))
    paths = {name: folders.tables / name for name in (*REQUIRED, *OPTIONAL) if name != ST}
    paths[ST] = folders.review / ST
    for name in REQUIRED:
        require(paths[name].is_file(), f'Missing clinical input: {name}')
    paths = {name: path for name, path in paths.items() if path.is_file()}
    hashes = snapshot(paths.values())
    tables = {name: table(path, REQUIRED.get(name, ())) for name, path in paths.items()}
    inventories = {participant(subject): scan_inventory(bundle.meta)[1] for subject, bundle in people.items()}
    rid_people = defaultdict(set)
    for ptid in inventories:
        rid_people[int(ptid.split('_')[-1])].add(ptid)
    for name, (fields, rows) in tables.items():
        if name == ST:
            validate_st(fields, rows)
            continue
        require(set(fields) & set(IDS + RIDS), f'Clinical identity column missing: {name}')
        for row in rows:
            person, number = row_identity(row)
            if person:
                rid_people[number].add(person)
    require(all(len(subjects) == 1 for subjects in rid_people.values()), 'Ambiguous clinical RID across participants.')
    # Index once, including RID-only rows, instead of scanning every table per person.
    grouped = defaultdict(list)
    by_image = {}
    for ptid, scans in inventories.items():
        for iid, day in scans.items():
            require(iid not in by_image, 'Ambiguous clinical EPI.')
            by_image[iid] = ptid, day
    for name, (fields, rows) in tables.items():
        for row in rows:
            if name == ST:
                person, iid, day = st_identity(row, fields)
                if iid not in by_image:
                    continue
                require((person, day) == by_image[iid], 'ST evidence conflicts with the selected EPI.')
            else:
                person, number = row_identity(row)
                person = person or next(iter(rid_people[number]), None)
            if person in people:
                grouped[person, name].append(row)
    for ptid, bundle in people.items():
        target = {name: record(fields, grouped[ptid, name], hashes[str(paths[name].resolve())])
                  for name, (fields, _) in tables.items()}
        bundle.meta['clinical'] = dict(version=1, tables=target)
    unchanged(hashes)


class ClinicalInputs:
    def __init__(self):
        self.records = {}
        self.missing = False
        self.rids = {}

    def register(self, data):
        profile = data.get('clinical')
        if profile is None:
            self.missing = True
            return
        ptid, scans = scan_inventory(data)
        rid = int(ptid.split('_')[-1])
        require(self.rids.setdefault(rid, ptid) == ptid, 'Ambiguous clinical RID across participants.')
        require(profile.get('version') == 1 and isinstance(profile.get('tables'), dict), 'Invalid clinical profile.')
        tables = profile['tables']
        require(set(REQUIRED) <= set(tables) <= set(REQUIRED) | set(OPTIONAL), 'Invalid clinical table inventory.')
        for name, item in tables.items():
            fields, rows = item['fields'], item['rows']
            require(isinstance(fields, list) and fields and len(fields) == len(set(fields))
                    and all(isinstance(f, str) and f for f in fields)
                    and set(REQUIRED.get(name, ())) <= set(fields) and isinstance(rows, list)
                    and all(isinstance(r, dict) and set(r) == set(fields)
                            and all(isinstance(v, str) for v in r.values()) for r in rows),
                    f'Invalid archived clinical table: {name}')
            source = item.get('source_sha256')
            require(isinstance(source, str) and len(source) == 64 and set(source) <= set('0123456789abcdef'),
                    'Invalid clinical source fingerprint.')
            require(item.get('sha256') == sha256(encode(fields, rows)).hexdigest(), 'Archived clinical table changed.')
            if name == ST:
                validate_st(fields, rows)
                for row in rows:
                    person, iid, day = st_identity(row, fields)
                    require(person == ptid and scans.get(iid) == day, 'ST evidence does not belong to participant.')
            else:
                require(set(fields) & set(IDS + RIDS), f'Clinical identity column missing: {name}')
                for row in rows:
                    person, number = row_identity(row)
                    require((not person or person == ptid) and number == int(ptid.split('_')[-1]),
                            'Clinical row does not belong to participant.')
        previous = self.records.setdefault(ptid, {})
        if previous:
            require(set(previous) == set(tables), 'Clinical table inventory differs for the same participant.')
        for name in tables:
            if name not in previous:
                previous[name] = tables[name]
            else:
                left, right = previous[name], tables[name]
                require(left['fields'] == right['fields'], 'Clinical table headers differ.')
                if name != ST:
                    require(left['rows'] == right['rows'], 'Conflicting participant clinical rows.')
                else:
                    combined = {row_key(row): row for row in [*left['rows'], *right['rows']]}
                    previous[name] = record(left['fields'], list(combined.values()), left.get('source_sha256'))

    def publish(self, root):
        if self.missing or not self.records:
            return {}
        people = list(self.records.values())
        common = set.intersection(*(set(person) for person in people))
        names = set(REQUIRED) | (set(OPTIONAL) & common)
        directory = Path(root) / 'archived-clinical'
        outputs = {}
        for name in sorted(names):
            fields = people[0][name]['fields']
            require(all(person[name]['fields'] == fields for person in people), 'Clinical table headers differ.')
            rows = [row for person in people for row in person[name]['rows']]
            directory.mkdir(parents=True, exist_ok=True)
            path = directory / name
            path.write_bytes(encode(fields, rows))
            outputs[path.relative_to(root).as_posix()] = sha(path)
        return outputs


def verified_clinical(root, receipt):
    """Return a directory only when every required clinical CSV is receipt-covered."""
    root = Path(root).resolve()
    files = receipt['files']
    names = {name.removeprefix('archived-clinical/') for name in files if name.startswith('archived-clinical/')}
    if not names:
        return None
    require(set(REQUIRED) <= names <= set(REQUIRED) | set(OPTIONAL), 'Incomplete archived clinical evidence.')
    directory = root / 'archived-clinical'
    require(directory.resolve() == directory and directory.is_dir()
            and {p.name for p in directory.glob('*.csv')} == names, 'Archived clinical evidence changed.')
    for name in names:
        path = directory / name
        require(path.resolve() == path and path.is_file() and sha(path) == files['archived-clinical/' + name],
                'Archived clinical evidence changed: ' + name)
    return root / 'archived-clinical'
