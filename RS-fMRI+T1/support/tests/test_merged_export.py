"""Run the public archive, review and export commands on relocated synthetic visits."""
import json
from pathlib import Path
import shutil
from zipfile import ZipFile

import pytest

from test_analysis_export import approve, export, study_fixture
from test_clinical_validation import fixture as clinical_fixture, write as csv_write
from test_study_commands import cli, make_existing_original, study_inputs, mayo_phase_row
from test_study_archive import archive, put
from support.pipeline._shared import read, sha, write
from support.start._study import STEP2_DIR, STEP3_DIR
from support.start._step_paths import register_step, step_path

QC = '🔴07-quality-control/code/06_00_review_cohort.py'


def make_batch(tmp, iid, *, separate=False):
    work = tmp / ('source-' + iid)
    work.mkdir()
    study = work / ('Batch_' + iid)
    tables = study_inputs(study)
    make_existing_original(work, study / STEP2_DIR)
    epi = study / STEP2_DIR / '999_S_9999/EPI'
    for p in [*tables.glob('*.csv'), study / 'collections/EPI.csv', *epi.glob('*.json')]:
        p.write_text(p.read_text().replace('200', iid))
    for p in list(epi.iterdir()):
        p.rename(epi / p.name.replace('_I200.', '_I' + iid + '.'))
    write(tables / 'MAYO_GO2.csv', [mayo_phase_row(iid, 'PA')])
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    if separate:
        # The original study and all source paths are offline during preparation and review.
        offline = study.rename(work / 'offline inputs')
        study.mkdir()
        (offline / STEP3_DIR).rename(study / STEP3_DIR)
    prepare = '🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py'
    cli(prepare, study)
    if separate:
        cli(prepare, study)
        assert not (study / 'Step01_selection').exists() and not (study / STEP2_DIR).exists()
    receipt = study / 'Step04A_preparation/binding/07.binding-receipt.json'
    plan, = json.loads((receipt.parent / '05.execution-plans.json').read_text())
    if separate:
        imaging = register_step(study, 'Step04B', study / 'Preprocessed scans')
        register_step(study, 'Step05', study / 'Denoised scans')
    else:
        imaging = study / '03-imaging'
    put(imaging / 'cohort.json', dict(receipt=str(receipt), sha256=sha(receipt), epi_keys=[plan['epi_key']]))
    _, _, original = study_fixture(work, approved=False, study=study, plan=plan, separate=separate)
    return study, sha(original)


def review_cohort(dest, ids):
    out = register_step(dest, 'Step07', dest / 'Shared decisions')
    flags = out / 'cohort-iqms/all_IQMs_with_QC_flags_clean.tsv'
    flags.parent.mkdir(parents=True)
    write(flags, [dict(sub='sub-999S9999', ses=f'ses-EPII{iid}T1I100', exclude_mriqc=int(iid == '201'))
                  for iid in ids])
    cli(QC, dest, 'preview')
    visual, = out.glob('postprocessing/*/visual_review.tsv')
    decisions = read(visual)
    for row in decisions:
        row.update(visual_qc_status='pass', reviewer='synthetic', review_date='2020-01-15',
                   euler_visual_qc_status='pass', euler_visual_qc_reason='synthetic site',
                   phase_review_status='pass', phase_review_reason='synthetic comparison')
    write(visual, decisions)
    cli(QC, dest, 'finalize', '--cohort-complete')
    master = Path(json.loads((out / 'finalization.json').read_text())['final_qc'])
    assert {r['epi_image_id']: r['final_qc_status'] for r in read(master)} == {
        '200': 'include', '201': 'exclude', '202': 'include'}
    assert export(dest).returncode != 0 and not (step_path(dest, 'Step08') / 'analysis').exists()
    tables = dest / 'LONI_download/clindata'
    tables.mkdir(parents=True)
    _, _, dx, pt = clinical_fixture(dest.parent)
    shutil.copyfile(dx, tables / 'DXSUM.csv')
    shutil.copyfile(pt, tables / 'PTDEMOG.csv')
    evidence = dest / 'review/confirmed-st-absence.csv'
    evidence.parent.mkdir(exist_ok=True)
    csv_write(evidence, [dict(IMAGE_ID='202', PTID='999_S_9999', MRI_STUDY_DATE='2020-01-01',
                              ST_STATUS='confirmed_absent', EVIDENCE_REF='synthetic')])
    cli(QC, dest, 'clinical')
    audit = read(out / 'inclusion/inclusion_audit.tsv')
    assert len(audit) == 2 and [r['IMAGE_ID'] for r in audit if r['INCLUSION_STATUS'] == 'eligible'] == ['200']


@pytest.mark.parametrize('workspace', [False, True])
def test_merged_export_is_limited_to_eligible_runs(tmp_path, workspace):
    ids = ['200', '201', '202']
    sets, hashes = [], {}
    for iid in ids:
        study, hashes[iid] = make_batch(tmp_path, iid, separate=workspace)
        target = tmp_path / ('archive-' + iid)
        if workspace:
            # A stale conversion must not become the source for a relocated dataset.
            (study / 'nifti_from_dicom/999_S_9999/EPI').mkdir(parents=True)
            if iid == '200':
                record = study / STEP3_DIR / 'adni_verification.json'
                saved = record.read_bytes()
                record.write_bytes(saved + b' ')
                assert 'verification record changed' in archive('pack', study, '--output', target, fail=True)
                record.write_bytes(saved)
        archive('pack', study, '--output', target)
        archive('verify', target)
        if workspace:
            assert not (study / '03-imaging').exists()
            assert (study / 'Denoised scans/processed-pairs.json').is_file()
        sets.append(target)
        study.rename(study.with_name('offline'))
    dest = tmp_path / 'merged cohort'
    if workspace:
        dest.mkdir()
        archive('merge', *sets, '--step-dir', dest / 'Combined visits')
        cohort = dest / 'Combined visits/cohort'
    else:
        archive('merge', *sets, '--output', dest)
        cohort = dest
    mapping = json.loads((cohort / 'bids/sub-999S9999/sub-999S9999_mapping.json').read_text())
    assert {r['BatchID']: r['FMRI']['ImageID'] for r in mapping['Sessions']} == {'Batch_' + i: i for i in ids}
    # Rebuild a fresh study from the selected ZIPs alone, without the shared archive or original paths.
    selected = [folder / '999_S_9999.zip' for folder in sets[:2]]
    for path, iid in zip(selected, ids):
        with ZipFile(path) as bundle:
            evidence = json.loads(bundle.read('manifest.json'))['step4a']
        assert [row['EPI_IMAGE_ID'] for row in evidence['epi']] == [iid]
        assert [row['IMAGE_ID'] for row in evidence['quality']] == [iid]
    fresh = tmp_path / 'Reprocess visits'
    archive('merge', *selected, '--reprocess', '--output', fresh)
    assert not (fresh / '03-imaging').exists() and not (fresh / 'derivatives').exists()
    bids = fresh / 'bids'
    assert (bids / 'README').is_file() and (bids / '.bidsignore').is_file()
    record = json.loads((bids / 'adni_verification.json').read_text())
    assert set(record['sources']) == {'200', '201'}
    assert record['sources']['200']['selection_sha256'] != record['sources']['201']['selection_sha256']
    prepare = '🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py'
    for _ in range(2):
        cli(prepare, fresh, '--step-dir', fresh / 'Step04A_preparation')
    plans = json.loads((fresh / 'Step04A_preparation/binding/05.execution-plans.json').read_text())
    assert {(p['epi_image_id'], p['t1_image_id']) for p in plans} == {('200', '100'), ('201', '100')}
    assert all(Path(p['epi']['BIDS_ROOT']) == bids for p in plans)
    out = dest / 'Approved exports'
    assert export(dest, '--step-dir', out).returncode != 0 and not (out / 'analysis').exists()
    assert export(dest, '--format', 'bids').returncode != 0
    review_cohort(dest, ids)
    result = export(dest)
    assert result.returncode == 0, result.stdout + result.stderr
    fc, = (out / 'analysis').rglob('fc.tsv')
    assert 'EPII200T1I100' in fc.parts and sha(fc) == hashes['200']
    assert {p.name for p in (out / 'analysis').glob('*/tsv/*/*') if p.is_dir()} == {'EPII200T1I100'}
    assert 'already_exported' in export(dest).stdout
    verify_bids_subset(dest, cohort / 'bids')
    dx = dest / 'LONI_download/clindata/DXSUM.csv'
    dx.write_text(dx.read_text() + '\n')
    assert export(dest).returncode != 0 and sha(fc) == hashes['200']
    assert export(dest, '--format', 'bids').returncode != 0


def verify_bids_subset(study, source):
    result = export(study, '--format', 'bids')
    assert result.returncode == 0, result.stdout + result.stderr
    root, = (step_path(study, 'Step08') / 'analysis').glob('*/bids')
    data = json.loads((root / 'sub-999S9999/sub-999S9999_mapping.json').read_text())
    session, = data['Sessions']
    assert session['SessionID'] == 'ses-EPII200T1I100'
    assert {p.name for p in root.glob('sub-*/ses-*')} == {session['SessionID']}
    assert len(list(root.rglob('*.nii.gz'))) == 2
    for role in ('FMRI', 'T1'):
        for extension in ('.nii.gz', '.json'):
            name = session[role]['BIDSStem'] + extension
            assert sha(root / name) == sha(source / name)
            assert not (root / name).samefile(source / name)
    assert 'already_exported' in export(study, '--format', 'bids').stdout
    edited = root / (session['FMRI']['BIDSStem'] + '.json')
    edited.write_text('edited')
    assert export(study, '--format', 'bids').returncode != 0 and edited.read_text() == 'edited'


def test_single_study_bids_export_uses_the_frozen_participant_record(tmp_path):
    study, _ = make_batch(tmp_path, '200')
    approve(study)
    source = study / STEP3_DIR
    record = source / 'sub-999S9999/sub-999S9999_mapping.json'
    saved = record.read_bytes()
    record.write_bytes(saved + b'\n')
    assert export(study, '--format', 'bids').returncode != 0
    assert not list((study / 'Step08_export/analysis').glob('*/bids'))
    record.write_bytes(saved)
    receipt, = (study / '03-imaging/cases').glob('*/results/*/*/s10/*/archive_ready.json')
    before = receipt.read_bytes()
    for fields in ({'functional_outputs_valid': False}, {'xcpd_status': 'failed'},
                   {'xcpd_attempt': '/other/runs/attempt-002'}):
        proof = json.loads(before)
        proof['runs'][0].update(fields)
        put(receipt, proof)
        assert export(study, '--format', 'bids').returncode != 0
        assert not list((study / 'Step08_export/analysis').glob('*/bids'))
    receipt.write_bytes(before)
    verify_bids_subset(study, source)
