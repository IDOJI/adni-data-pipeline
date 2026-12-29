"""XCP-D configuration, run identity and derivative file formats."""
import hashlib
import json
import math
from pathlib import Path
import re
import uuid

import numpy as np
import pandas as pd

from support.pipeline._shared import sha

KEYS = ('sub', 'ses', 'task', 'run', 'acq', 'dir', 'echo', 'rec')


def load(path):
    return json.loads(Path(path).read_text())


def clean(value):
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.' + uuid.uuid4().hex + '.writing')
    tmp.write_text(json.dumps(clean(value), ensure_ascii=False, indent=2, allow_nan=False) + '\n')
    tmp.replace(path)


def digest(value):
    return hashlib.sha256(json.dumps(clean(value), sort_keys=True).encode()).hexdigest()


def tsv(path, rows, columns=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(rows, columns=columns) if columns else pd.DataFrame(rows)
    if not len(frame.columns):
        frame = pd.DataFrame(columns=list(KEYS) + ['config_id', 'status'])
    tmp = path.with_name(path.name + '.' + uuid.uuid4().hex + '.writing')
    frame.to_csv(tmp, sep='\t', index=False, na_rep='NA')
    tmp.replace(path)


def table(path):
    return pd.read_csv(path, sep='\t', dtype=str, keep_default_na=False).replace('NA', '').to_dict('records')


def entities(path):
    return {k: v for k, v in re.findall(r'(?:^|_)([A-Za-z0-9]+)-([^_.]+)', Path(path).name)}


def identity(path):
    e = entities(path)
    return {k: (k + '-' + e[k] if k in ('sub', 'ses', 'task', 'run') else e[k]) if k in e else '' for k in KEYS}


def key(row):
    return tuple(str(row.get(k) or '') for k in KEYS)


def run_key(row):
    return '_'.join(str(row.get(k)) for k in ('sub', 'ses', 'task', 'run') if row.get(k)) + '-' + digest(key(row))[:10]


def unique(rows, label):
    keys = [key(r) for r in rows]
    if len(keys) != len(set(keys)):
        raise ValueError('Duplicate run identity in ' + label)
    configs = {r['config_id'] for r in rows if r.get('config_id')}
    if len(configs) > 1:
        raise ValueError('Mixed pipeline configurations in ' + label)


def exact_one(paths, label):
    paths = list(paths)
    if len(paths) != 1:
        raise ValueError(f'{label}: expected one file; found {len(paths)}')
    return paths[0]


def same_run(path, row):
    return key(identity(path)) == key(row)


def file_for(root, row, pattern):
    return exact_one([p for p in root.glob('sub-*/**/func/' + pattern) if same_run(p, row)], pattern)


def read_xcp_tsv(path, index_col=None):
    frame = pd.read_csv(path, sep='\t', index_col=index_col)
    frame.columns = [re.sub(r'_hash-[A-Za-z0-9]+$', '', str(c)) for c in frame.columns]
    if frame.columns.duplicated().any():raise ValueError('Conflicting hashed QC columns')
    if index_col is not None:
        frame.index = [re.sub(r'_hash-[A-Za-z0-9]+$', '', str(c)) for c in frame.index]
        if frame.index.duplicated().any():raise ValueError('Duplicate ROI labels')
    return frame
