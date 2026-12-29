"""Run the synthetic pairing guide through the user-facing entry points."""
import csv
import json
from pathlib import Path
import subprocess
import sys

from support.start._study import STEP2_DIR, STEP3_DIR


ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / 'support/reproducibility/00_24_run_pairing_example.py'


def run(root, *args):
    return subprocess.run([sys.executable, EXAMPLE, '--root', root, *args], text=True, capture_output=True)


def test_pairing_guide_checks_a_tie_and_two_distinct_sessions(tmp_path):
    root = tmp_path / 'synthetic study'
    result = run(root)
    assert result.returncode == 0, result.stderr
    report = json.loads((root / 'verification.json').read_text())
    assert report['status'] == 'PASS' and report['analysis_ready'] == 0
    assert report['sessions'] == ['ses-EPII200T1I100', 'ses-EPII201T1I101']
    with (root / '01-selection/images/03.epi-t1-candidates.csv').open(newline='') as stream:
        candidates = list(csv.DictReader(stream))
    assert sorted((r['T1_IMAGE_ID'], r['SIGNED_T1_MINUS_EPI_DAYS']) for r in candidates
                  if r['EPI_IMAGE_ID'] == '200' and r['REFERENCE_ELIGIBLE'] == 'True') == [('100', '0'), ('101', '10')]
    source_root = root / STEP2_DIR
    bids_root = root / STEP3_DIR
    data = json.loads((bids_root / 'sourcedata/sub-999S9999.json').read_text())
    assert not (root / 'metadata/bids_path_mapping.json').exists()
    assert len(data['Sessions']) == 2
    for session in data['Sessions']:
        for role in ('FMRI', 'T1'):
            scan = session[role]
            source = source_root / scan['OriginalStem']
            target = bids_root / scan['BIDSStem']
            for ext in ('.nii.gz', '.json'):
                assert source.with_suffix(ext).is_file() and target.with_suffix(ext).is_file()
                assert not source.with_suffix(ext).samefile(target.with_suffix(ext))
            backup = bids_root / f"sourcedata/conversion/original-json/I{scan['ImageID']}.json"
            assert backup.read_bytes() == source.with_suffix('.json').read_bytes()
    assert len(list(bids_root.glob('sub-*/ses-*/func/*.nii.gz'))) == 2
    assert len(list(bids_root.glob('sub-*/ses-*/anat/*_T1w.nii.gz'))) == 2
    assert (root / 'metadata/binding/07.binding-receipt.json').is_file()

    before = {p: p.stat().st_mtime_ns for p in root.rglob('*') if p.is_file()}
    assert run(root).returncode != 0
    repeat = run(root, '--verify-only')
    assert repeat.returncode == 0, repeat.stderr
    assert before == {p: p.stat().st_mtime_ns for p in root.rglob('*') if p.is_file()}

    sidecar = next(bids_root.glob('sub-*/ses-*/func/*.json'))
    altered = sidecar.read_bytes() + b'\n'
    sidecar.write_bytes(altered)
    changed = run(root, '--verify-only')
    assert changed.returncode != 0 and 'changed' in changed.stderr
    assert sidecar.read_bytes() == altered


def test_pairing_guide_rejects_repository_output():
    assert run(ROOT).returncode != 0
