"""Participant-level records for joint review, export and harmonization."""
from collections import defaultdict
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from support.pipeline._clinical_identity import ptid_from_sub
from support.pipeline._participant_metadata import read_subject, selection_digest, subject_path
from support.pipeline._scan_contract import participant


def write_records(folder, step, action, records, *, replace=False):
    """Publish one record per PTID with no dependency on another person's JSON."""
    for ptid, value in sorted(records.items()):
        directory = Path(folder) / participant(ptid)
        path = subject_path(directory, step, action)
        if directory.resolve() != directory or path.is_symlink():
            raise ValueError(f'Redirected participant output: {path}')
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        record = dict(version=1, subject=ptid, step=step, actions={})
        if path.exists():
            existing = read_subject(directory, step, ptid, action=action)
            if not isinstance(existing.get('actions'), dict) or existing != dict(record, actions=existing['actions']):
                raise ValueError(f'Invalid participant record: {path}')
            record = existing
        content = json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)
        payload = json.loads(content)
        if action in record['actions']:
            if record['actions'][action] == payload:
                continue
            if not replace:
                raise ValueError(f'Participant {action} record changed: {path}')
        record['actions'][action] = payload
        with NamedTemporaryFile(mode='w', dir=directory, delete=False, encoding='utf-8') as stream:
            pending = Path(stream.name)
            try:
                json.dump(dict(record, record_sha256=selection_digest(record)), stream, indent=2, sort_keys=True,
                          ensure_ascii=False, allow_nan=False)
                stream.write('\n')
                stream.flush()
                pending.replace(path)
            finally:
                pending.unlink(missing_ok=True)


def review_records(folder, action, rows, **settings):
    """Keep the participant's own decisions and the settings used to derive them."""
    grouped = defaultdict(list)
    for row in rows:
        ptid = ptid_from_sub(row['sub'])
        if any(row.get(k) and participant(row[k]) != ptid for k in ('ptid', 'PTID')):
            raise ValueError('Review participant identity mismatch.')
        grouped[ptid].append(row)
    write_records(folder, 'Step07', action,
                  {ptid: dict(settings=settings, rows=items) for ptid, items in grouped.items()},
                  replace=action == 'preview')
