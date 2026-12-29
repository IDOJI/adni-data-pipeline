"""Read-only BIDS identity checks and lossless, policy-bound EPI handoffs."""
from __future__ import annotations
import argparse
import csv
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from support.pipeline import _bound_plans
from support.pipeline._bound_plans import (LEGACY_VERSION as VERSION, NAMES, bind, identity_fields, iid,
                                           inspect_file, inspect_header, load_expected, path_within,
                                           proof_files, read_csv, read_json, resident, scanner, sha, true)


def write_csv(path, rows, fields):
    with Path(path).open('x', encoding='utf-8', newline='') as stream:
        w = csv.DictWriter(stream, fieldnames=fields); w.writeheader(); w.writerows(rows)


def run(config):
    cfg = read_json(config)
    out = Path(cfg['output_dir']); prefix = cfg.get('prefix', '')
    inputs = {k: Path(cfg[k]).resolve() for k in ('images', 'epi_manifest', 'pairing_receipt')}
    inputs['config'] = Path(config).resolve()
    inputs.update({f'hash_evidence_{i}': Path(p).resolve() for i, p in enumerate(cfg['hash_evidence'])})
    before = {k: sha(p) for k, p in inputs.items()}
    prior = proof_files(inputs['pairing_receipt'])
    # New collection-driven selection produces the candidate registry itself.
    # Keep existing private Research receipts readable without reinterpreting them.
    if prior.get('kind') in {'date_based_selection_v2', 'date_based_selection_v3'}:
        candidates = prior['outputs']['candidates']
    elif not prior.get('kind'):
        candidates = prior['inputs']['candidates']
    else:
        raise ValueError('Unsupported pairing receipt kind')
    if sha(inputs['images']) != candidates['sha256']:
        raise ValueError('Image registry does not match pairing evidence')
    epi_hashes = {m['sha256'] for m in prior['outputs'].values() if m['path'].endswith('04.epi-analysis-manifest.csv')}
    if sha(inputs['epi_manifest']) not in epi_hashes:
        raise ValueError('EPI manifest does not match pairing evidence')
    targets = {k: out / (prefix + n) for k, n in NAMES.items()}
    if any(p.exists() for p in targets.values()):
        raise FileExistsError('Use a new binding output directory/prefix')
    result = bind(read_csv(inputs['images']), read_csv(inputs['epi_manifest']), cfg['bids_roots'], load_expected(cfg['hash_evidence']))
    image_rows, files, linked, plans = result
    if not linked:
        raise ValueError('Empty EPI population')
    if before != {k: sha(p) for k, p in inputs.items()}:
        raise ValueError('Input changed during verification')
    # Recheck current file snapshots, not just a saved historical validator result.
    for row in files:
        if row['STATUS'] == 'verified' and (sha(row['NIFTI_PATH']) != row['NIFTI_SHA256'] or sha(row['JSON_PATH']) != row['JSON_SHA256']):
            raise ValueError('BIDS file changed during verification')
    summary = {'version': VERSION, 'source_images': len(image_rows), 'retained_epi': len(linked),
               'file_observations': len(files), 'file_status': dict(Counter(r['STATUS'] for r in files)),
               'image_status': dict(Counter(r['BIDS_STATUS'] for r in image_rows)),
               'preprocessing_ready': len(plans), 'held_epi': len(linked) - len(plans),
               'analysis_ready': 0, 'scope': 'identity/hash/header validation; no imaging quality approval or compute launch'}
    out.mkdir(parents=True, exist_ok=True)
    published = []
    try:
        for k, rows in [('images', image_rows), ('files', files), ('epi', linked)]:
            fields = list(rows[0]) if rows else ['STATUS', 'REASON']
            write_csv(targets[k], rows, fields); published.append(targets[k])
        for k, value in [('plans', plans), ('summary', summary)]:
            with targets[k].open('x') as f: json.dump(value, f, ensure_ascii=False, indent=2)
            published.append(targets[k])
        receipt = {'version': VERSION, 'created_utc': datetime.now(timezone.utc).isoformat(),
                   'inputs': {k: {'path': str(p), 'sha256': before[k]} for k, p in inputs.items()},
                   'outputs': {k: {'path': str(p.resolve()), 'sha256': sha(p)} for k, p in targets.items() if k != 'receipt'},
                   **_bound_plans.validation_sources(__file__)}
        with targets['receipt'].open('x') as f: json.dump(receipt, f, ensure_ascii=False, indent=2)
        published.append(targets['receipt'])
    except Exception:
        for p in published: p.unlink()
        raise
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--config', type=Path, required=True)
    print(json.dumps(run(p.parse_args().config), ensure_ascii=False, indent=2))


if __name__ == '__main__': main()
