"""Run the synthetic pairing guide through the user-facing entry points."""
import csv
import json
from pathlib import Path
import subprocess
import sys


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
    assert not list((root / 'nifti_from_dicom').glob('*/*/*.nii.gz'))
    mapping = json.loads((root / 'metadata/bids_path_mapping.json').read_text())['files']
    assert len(mapping) == 8 and all(not (root / item['original']).exists() for item in mapping)
    assert {Path(item['backup']).stem for item in mapping if 'backup' in item} == {'I100', 'I101', 'I200', 'I201'}
    assert all((root / item['bids']).is_file() for item in mapping)
    assert len(list((root / 'bids').glob('sub-*/ses-*/func/*.nii.gz'))) == 2

    before = {p: p.stat().st_mtime_ns for p in root.rglob('*') if p.is_file()}
    assert run(root).returncode != 0
    repeat = run(root, '--verify-only')
    assert repeat.returncode == 0, repeat.stderr
    assert before == {p: p.stat().st_mtime_ns for p in root.rglob('*') if p.is_file()}

    sidecar = next((root / 'bids').glob('sub-*/ses-*/func/*.json'))
    altered = sidecar.read_bytes() + b'\n'
    sidecar.write_bytes(altered)
    changed = run(root, '--verify-only')
    assert changed.returncode != 0 and 'changed' in changed.stderr
    assert sidecar.read_bytes() == altered


def test_pairing_guide_rejects_repository_output():
    assert run(ROOT).returncode != 0
