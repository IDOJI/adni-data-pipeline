"""Read-only source handling and external, versioned validation artifacts."""
from contextlib import contextmanager
from contextvars import ContextVar
import csv
import hashlib
import json
import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def resident(path):
    try:
        s = Path(path).stat()
        return Path(path).is_file() and not (getattr(s, 'st_flags', 0) & 0x40000000)
    except OSError:
        return False


def resident_sha(path):
    if not resident(path):
        raise ValueError(f'File unavailable or cloud-only: {path}')
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        if getattr(os.fstat(stream.fileno()), 'st_flags', 0) & 0x40000000:
            raise ValueError('File became cloud-only')
        for block in iter(lambda: stream.read(8 << 20), b''):
            h.update(block)
    return h.hexdigest()


def read_json(path):
    if not resident(path):
        raise ValueError(f'Unavailable JSON: {path}')
    return json.loads(Path(path).read_text())


def true(v):
    return str(v).lower() in ('true', '1', 'yes')


_archive_descriptions = ContextVar('archive_descriptions', default=frozenset())


@contextmanager
def archiving_step3(datasets):
    """Limit the missing-root exception to Step 6's mapped participant inputs."""
    token = _archive_descriptions.set(frozenset(dataset / 'dataset_description.json' for dataset in datasets))
    try:
        yield
    finally:
        _archive_descriptions.reset(token)


def omitted_description(name, path):
    # Older Step 4 receipts pinned this optional file. Step 6 independently
    # validates the participant mapping, scan hashes and any checksummed snapshot.
    return (name == 'description' and path in _archive_descriptions.get()
            and path.resolve() == path and not path.exists() and not path.is_symlink())


def proof_files(receipt):
    x = read_json(receipt)
    for kind in ('inputs', 'outputs'):
        for name, meta in x[kind].items():
            # Older Step 4A receipts also listed the redundant dataset-level task file.
            if (kind == 'inputs' and name == 'task_metadata' and x.get('version') == 'bids-image-pair-v4'
                    and Path(meta['path']).name == 'task-rest_bold.json'):
                continue
            if kind == 'inputs' and omitted_description(name, Path(meta['path'])):
                continue
            if resident_sha(meta['path']) != meta['sha256']:
                raise ValueError(f'{kind} evidence fingerprint changed: {meta["path"]}')
    return x


def read(path, required=()):
    path = Path(path)
    with path.open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.DictReader(stream, delimiter='\t' if path.suffix == '.tsv' else ',')
        fields = reader.fieldnames or []
        if len(set(fields)) != len(fields) or not set(required) <= set(fields):
            raise ValueError('Missing or duplicate required columns in ' + path.name)
        rows = list(reader)
        if any(None in row or any(v is None for v in row.values()) for row in rows):
            raise ValueError('Malformed delimited rows in ' + path.name)
    return rows


def write(path, rows, fields=None):
    rows = list(rows)
    fields = fields or list(dict.fromkeys(k for row in rows for k in row))
    if not fields:
        raise ValueError('An empty output requires an explicit schema')
    with Path(path).open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter='\t' if Path(path).suffix == '.tsv' else ',')
        writer.writeheader()
        writer.writerows(rows)


def new_output(path, inputs, *, allow_empty=False):
    path = Path(path).resolve()
    if path == REPO or REPO in path.parents or path in REPO.parents:
        raise ValueError('Results must be outside the repository')
    if path.exists() and not (allow_empty and path.is_dir() and not any(path.iterdir())):
        raise ValueError('Use a new output directory')
    for item in inputs:
        item = Path(item).resolve()
        if path == item or path in item.parents or item in path.parents:
            raise ValueError('Output and input paths must be disjoint')
    return path


def snapshot(inputs):
    return {str(Path(p).resolve()): sha(p) for p in inputs}


def unchanged(record):
    if any(sha(path) != value for path, value in record.items()):
        raise ValueError('A source changed during validation')


def finish(output, kind, inputs, summary):
    unchanged(inputs)
    value = {'kind': kind, 'inputs_sha256': inputs, 'summary': summary,
             'outputs_sha256': {p.name: sha(p) for p in sorted(output.iterdir()) if p.is_file()},
             'shared_io_sha256': sha(__file__), 'analysis_ready': False}
    (output / 'artifact.json').write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')
    return value


def verify_bundle(directory, kind):
    directory = Path(directory).resolve()
    record = json.loads((directory / 'artifact.json').read_text())
    if record.get('kind') != kind:
        raise ValueError('Unexpected validation artifact kind')
    for name, digest in record['outputs_sha256'].items():
        if Path(name).name != name or sha(directory / name) != digest:
            raise ValueError('Validation artifact changed: ' + name)
    return record
