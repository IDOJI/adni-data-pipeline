#!/usr/bin/env python3
"""Exercise Image ID selection and BIDS binding offline with a synthetic study."""
from importlib import import_module
import sys
from pathlib import Path
import argparse
import subprocess

import numpy as np

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

ROOT = Path(__file__).resolve().parents[2]
from support.pipeline._shared import read, sha, unchanged, verify_bundle
_convert_dicom = import_module('🔴03-bids.code._02_03_convert_dicom')
original_stem = _convert_dicom.original_stem
verify_conversion = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code._02_29_prepare_metadata').verify_conversion
binding = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code.bids_identity._02_26_bind_pairs')
_run_synthetic_example = import_module('support.reproducibility._00_21_run_synthetic_example')
external = _run_synthetic_example.external
image = _run_synthetic_example.image
table = _run_synthetic_example.table
write_json = _run_synthetic_example.write_json


SUBJECT = '999_S_9999'
SCANS = (
    ('100', 'T1', '2020-01-01'),
    ('101', 'T1', '2020-01-11'),
    ('200', 'EPI', '2020-01-01'),
    ('201', 'EPI', '2020-01-09'),
    ('202', 'EPI', '2020-01-06'),
)
WARNING = 'Synthetic pairing example only. No imaging pipeline or clinical inclusion was evaluated.'


def make_inputs(root):
    root.mkdir(parents=True, mode=0o700)
    (root / 'SYNTHETIC_ONLY.txt').write_text(WARNING + '\n')
    tables = root / 'LONI_download/clindata'
    collections = {'T1': [], 'EPI': []}
    scans, grades, nfq = [], [], []
    scanner = dict(Manufacturer='Siemens', ManufacturersModelName='Synthetic', MagneticFieldStrength=3.0)
    for iid, modality, day in SCANS:
        epi = modality == 'EPI'
        label, description = ('BOLD', 'Resting State fMRI') if epi else ('T1w', 'MPRAGE')
        uid = '1.2.' + iid
        study = day.replace('-', '')
        # Keep the same visit label across acquisitions. Actual dates decide the pairs.
        collections[modality].append({'Image Data ID': 'I' + iid, 'Subject': SUBJECT, 'Acq Date': day,
                                      'Visit': 'bl', 'Phase': 'ADNI3', 'Description': description, **scanner})
        scans.append(dict(image_id=iid, ParticipantID=SUBJECT, StudyDate=day, SeriesType=label,
                          SeriesDescription=description, SeriesInstanceUID=uid, StudyInstanceUID='1.3.' + study,
                          LONIStudy='S' + study, LONISeries='S' + iid, SeriesNumber=iid,
                          MRIProtocolPhase='ADNI3', SeriesTime='12:00:00'))
        grades.append(dict(LONI_IMAGE='I' + iid, PTID=SUBJECT, RID='9999', SERIES_DATE=day,
                           SERIES_TYPE=label, SERIESINSTANCEUID=uid, STUDYINSTANCEUID='1.3.' + study,
                           LONI_STUDY='S' + study, LONI_SERIES='S' + iid, SERIES_QUALITY='2',
                           SERIES_SELECTED='TRUE', STUDY_OVERALLPASS='1', PROTOCOL_STATUS='1',
                           STUDY_PROTOCOL_STATUS='1', SERIES_COMMENTS='', PROTOCOL_COMMENTS='',
                           STUDY_COMMENTS='', STUDY_PROTOCOL_COMMENT=''))
        if epi:
            nfq.append(dict(LONIImage='I' + iid, RID='9999', StudyDate=day, SeriesInstanceUID=uid,
                            OVERALLQC='2', SLICETIMING=''))

        # Supply even the tied EPI in the archive to check that conversion respects Step 1.
        stem = root / 'nifti_from_dicom' / SUBJECT / modality / f'{SUBJECT}_{modality}_{day}_I{iid}'
        shape = (4, 4, 4, 8) if epi else (4, 4, 4)
        image(stem.with_suffix('.nii.gz'), np.full(shape, int(iid), dtype=np.int16), tr=2.0)
        metadata = dict(**scanner, SeriesInstanceUID=uid, ImageID=iid, AcquisitionDateTime=day + 'T12:00:00')
        if epi:
            metadata.update(RepetitionTime=2.0, SliceTiming=[0.0, .5, 1.0, 1.5], PhaseEncodingDirection='j')
        write_json(stem.with_suffix('.json'), metadata)

    for modality, rows in collections.items():
        table(root / 'collections' / (modality + '.csv'), rows)
    table(tables / 'MRIQC.csv', scans)
    table(tables / 'MAYO_ADNI3.csv', grades)
    table(tables / 'MAYO_GO2.csv', [], ['LONI_IMAGE', 'PTID'])
    table(tables / 'DELMRSCANS.csv', [], ['IMAGEID', 'SUBJECTID', 'SCANDATE', 'DELETEDATE'])
    table(tables / 'NFQ.csv', nfq)


def run(root):
    make_inputs(root)
    select = ROOT / '🔴01-selection/code/01_00_select_scans.py'
    bids = ROOT / '🔴03-bids/code/02_00_prepare_bids.py'
    prepare = ROOT / '🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py'
    for command in ([select, root], [bids, root], [prepare, root]):
        subprocess.run([sys.executable, *command], check=True)


def expect(label, actual, expected):
    if actual != expected:
        raise ValueError(f'{label} differs from the synthetic reference. Expected {expected}, found {actual}')


def verify(root):
    expect('Study marker', (root / 'SYNTHETIC_ONLY.txt').read_text().strip(), WARNING)
    selection = root / '01-selection/images'
    receipt = selection / '07.run-manifest.json'
    source = verify_bundle(root / '01-selection/source-qc', 'source_qc_v1')
    unchanged(source['inputs_sha256'])
    binding.proof_files(receipt)
    pairs = read(root / 'metadata/bids_session_mapping.tsv')
    expect('Selected pairs', sorted((p['epi_image_id'], p['t1_image_id'], p['interval_days']) for p in pairs),
           [('I200', 'I100', '0'), ('I201', 'I101', '2')])
    expect('Download list', sorted((selection / '09.download-candidates.txt').read_text().splitlines()),
           ['I100', 'I101', 'I200', 'I201'])
    review = read(selection / '05.pairing-review.csv')
    expect('Held tie', [(r['EPI_IMAGE_ID'], r['T1_PAIRING_STATUS'], r['T1_TOP_CANDIDATE_IDS']) for r in review],
           [('202', 'cross_date_tie_review', '100;101')])

    hashes = verify_conversion(root / 'bids', receipt)
    expect('Converted images', sorted(r['SOURCE_IMAGE_ID'] for r in read(hashes)), ['100', '101', '200', '201'])
    bound = root / '02-bids/binding/07.binding-receipt.json'
    outputs = binding.proof_files(bound)['outputs']
    plans = binding.read_json(outputs['plans']['path'])
    sessions = []
    for entry in plans:
        plan = binding.verify_plan(bound, entry['epi_key'])
        for role in ('epi', 't1'):
            row = plan[role]
            original = root / 'nifti_from_dicom' / original_stem(row).with_suffix('.nii.gz')
            expect('Original NIfTI I' + row['IMAGE_ID'], sha(original), row['NIFTI_SHA256'])
        sessions.append('ses-' + plan['session'])
    expect('Bound sessions', sorted(sessions), ['ses-EPII200T1I100', 'ses-EPII201T1I101'])
    expect('BIDS sessions', sorted(p.name for p in (root / 'bids').glob('sub-*/ses-*')), sorted(sessions))
    summary = binding.read_json(outputs['summary']['path'])
    counts = {key: summary[key] for key in ('retained_epi', 'held_epi', 'preprocessing_ready', 'analysis_ready')}
    expect('Binding counts', counts, dict(retained_epi=3, held_epi=1, preprocessing_ready=2, analysis_ready=0))
    return dict(status='PASS', scope=WARNING, sessions=sorted(sessions), **counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=external, required=True, help='New study directory outside the repository')
    parser.add_argument('--verify-only', action='store_true', help='Recheck a completed example without writing')
    args = parser.parse_args()
    report = args.root / 'verification.json'
    try:
        if not args.verify_only:
            run(args.root)
        result = verify(args.root)
        if args.verify_only:
            expect('Saved result', binding.read_json(report), result)
        else:
            write_json(report, result)
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'Pairing example failed. {exc}\n')
    print(f'PASS · 2 verified pairs, 1 held tie, 0 analysis-ready scans. See {report}')


if __name__ == '__main__':
    main()
