#!/usr/bin/env python3
"""Exercise Image ID selection and BIDS binding offline with a synthetic study."""
from importlib import import_module
import sys
from pathlib import Path
import argparse
import shutil
import subprocess

import numpy as np

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

ROOT = Path(__file__).resolve().parents[2]
from support.start._step_paths import step_path
from support.pipeline._participant_metadata import paired_metadata
from support.pipeline._scan_contract import bids_metadata
from support.pipeline._shared import read, sha, unchanged, verify_bundle
from support.start._study import STEP2_DIR, STEP2_DIRS, STEP3_DIR, study_bids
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

        if iid == '202':
            continue
        stem = root / STEP2_DIR / SUBJECT / modality / f'{SUBJECT}_{modality}_{day}_I{iid}'
        shape = (4, 4, 4, 8) if epi else (4, 4, 4)
        image(stem.with_suffix('.nii.gz'), np.full(shape, int(iid), dtype=np.int16), tr=2.0)
        metadata = dict(**scanner, SeriesInstanceUID=uid, AcquisitionDateTime=day + 'T12:00:00')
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
    inputs = root / STEP2_DIR
    write_json(root / 'synthetic-input-hashes.json',
               {p.relative_to(root).as_posix(): sha(p) for p in sorted(inputs.rglob('*')) if p.is_file()})
    for command in ([select, root], [bids, inputs], [prepare, root]):
        subprocess.run([sys.executable, *command], check=True)


def expect(label, actual, expected):
    if actual != expected:
        raise ValueError(f'{label} differs from the synthetic reference. Expected {expected}, found {actual}')


def verify(root):
    expect('Study marker', (root / 'SYNTHETIC_ONLY.txt').read_text().strip(), WARNING)
    selection = step_path(root, 'Step01') / 'images'
    receipt = selection / '07.run-manifest.json'
    source = verify_bundle(step_path(root, 'Step01') / 'source-qc', 'source_qc_v1')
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

    bids_root = study_bids(root) or root / STEP3_DIR
    evidence = verify_conversion(bids_root, receipt)
    records = read(evidence)
    expect('Converted images', sorted(r['SOURCE_IMAGE_ID'] for r in records), ['100', '101', '200', '201'])
    run = binding.read_json(evidence.with_name('conversion.json'))
    version = run['sidecar_fields_version']
    expect('Step 3 metadata format', run['source_layout'], 'Copied')
    hashes = binding.read_json(root / 'synthetic-input-hashes.json')
    matches = {}
    if version == 2:
        data = binding.read_json(bids_root / 'sourcedata/sub-999S9999.json')
        expect('Participant', data['SubjectID'], SUBJECT)
        for session in data['Sessions']:
            fmri, t1 = session['FMRI'], session['T1']
            matches[fmri['ImageID']] = t1['ImageID']
            matches[t1['ImageID']] = fmri['ImageID']
    source_dir = next((name for name in STEP2_DIRS if (root / name).is_dir()), STEP2_DIR)
    expect('Mapped originals', sorted(source_dir + '/' + r['ORIGINAL_NIFTI'].removesuffix('.nii.gz') + ext
                                      for r in records for ext in ('.nii.gz', '.json')), sorted(hashes))
    for record in records:
        iid = record['SOURCE_IMAGE_ID']
        image = bids_root / record['BIDS_NIFTI']
        sidecar = image.with_suffix('').with_suffix('.json')
        backup = bids_root / f'sourcedata/conversion/original-json/I{iid}.json'
        for ext, target in [('.nii.gz', image), ('.json', backup)]:
            original = source_dir + '/' + record['ORIGINAL_NIFTI'].removesuffix('.nii.gz') + ext
            source = root / original
            expect('Step 2 source hash', sha(source), hashes[original])
            expect('Independent Step 3 copy', not source.samefile(target), True)
            expect('Step 3 copy hash', sha(target), hashes[original])
        expect('Original JSON hash', sha(backup), record['ORIGINAL_JSON_SHA256'])
        expect('BIDS JSON hash', sha(sidecar), record['CONVERTED_JSON_SHA256'])
        row = dict(PTID=SUBJECT, IMAGE_ID=iid, MRI_STUDY_DATE=record['STUDY_DATE'], MODALITY=record['MODALITY'])
        raw = binding.read_json(backup)
        expected = paired_metadata(raw, row, matches[iid]) if version == 2 else bids_metadata(raw, row)
        expect('BIDS metadata', binding.read_json(sidecar), expected)
    bound = step_path(root, 'Step04A') / 'binding/07.binding-receipt.json'
    outputs = binding.proof_files(bound)['outputs']
    plans = binding.read_json(outputs['plans']['path'])
    sessions = []
    for entry in plans:
        plan = binding.verify_plan(bound, entry['epi_key'])
        for role in ('epi', 't1'):
            row = plan[role]
            expect('Bound NIfTI I' + row['IMAGE_ID'], sha(row['BIDS_NIFTI_PATH']), row['NIFTI_SHA256'])
        sessions.append('ses-' + plan['session'])
    expect('Bound sessions', sorted(sessions), ['ses-EPII200T1I100', 'ses-EPII201T1I101'])
    expect('BIDS sessions', sorted(p.name for p in bids_root.glob('sub-*/ses-*')), sorted(sessions))
    summary = binding.read_json(outputs['summary']['path'])
    counts = {key: summary[key] for key in ('retained_epi', 'held_epi', 'preprocessing_ready', 'analysis_ready')}
    expect('Binding counts', counts, dict(retained_epi=3, held_epi=1, preprocessing_ready=2, analysis_ready=0))
    return dict(status='PASS', scope=WARNING, sessions=sorted(sessions), **counts)


def pilot_inputs(root, pilot):
    expect('Study marker', (root / 'SYNTHETIC_ONLY.txt').read_text().strip(), WARNING)
    plan, = read(pilot / 'plan.tsv')
    expect('Synthetic pilot', (plan['reference'], plan['alternative']), ('100', '101'))
    bids = study_bids(root) or root / STEP3_DIR
    records = read(verify_conversion(bids, step_path(root, 'Step01') / 'images/07.run-manifest.json'))
    images = {row['SOURCE_IMAGE_ID']: bids / row['BIDS_NIFTI'] for row in records}
    hashes = binding.read_json(root / 'synthetic-input-hashes.json')
    source_dir = next((name for name in STEP2_DIRS if (root / name).is_dir()), STEP2_DIR)
    copies = []
    for arm, ids in [('reference', {'200', '100'}), ('alternative', {'200', '101'})]:
        for iid, modality, day in SCANS:
            if iid not in ids:
                continue
            stem = f'{SUBJECT}_{modality}_{day}_I{iid}'
            for suffix in ('.nii.gz', '.json'):
                relative = Path(SUBJECT) / modality / (stem + suffix)
                original = (source_dir / relative).as_posix()
                source = images[iid] if suffix == '.nii.gz' else bids / f'sourcedata/conversion/original-json/I{iid}.json'
                target = pilot / arm / STEP2_DIR / relative
                expect('Synthetic source hash', sha(source), hashes[original])
                if target.exists():
                    raise ValueError(f'Pilot input already exists: {target}')
                copies.append((source, target, hashes[original]))
    for source, target, digest in copies:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        expect('Synthetic pilot hash', sha(target), digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=external, required=True, help='New study directory outside the repository')
    parser.add_argument('--verify-only', action='store_true', help='Recheck a completed example without writing')
    parser.add_argument('--pilot-inputs', type=external, help='Prepare synthetic inputs in an existing pilot')
    args = parser.parse_args()
    if args.verify_only and args.pilot_inputs:
        parser.error('Choose --verify-only or --pilot-inputs')
    report = args.root / 'verification.json'
    try:
        if args.pilot_inputs:
            pilot_inputs(args.root, args.pilot_inputs)
            print('Prepared synthetic pilot inputs for both arms.')
            return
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
