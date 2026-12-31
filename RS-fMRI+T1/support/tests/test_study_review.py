"""Synthetic checks for the study-level review and binding commands."""
from importlib import import_module
import json
from pathlib import Path
import runpy
import sys

import pytest

from test_study_commands import cli, make_existing_original, mayo_phase_row, study_inputs
from test_source_qc import write
from test_xcpd_integrated import cfg, finalrow
from support.pipeline import _xcpd_review as xcpd
from support.pipeline._shared import read, sha
from support.start._study import LAB, PIPELINE, settings


@pytest.fixture
def review_module():
    return import_module('🔴07-quality-control.code.internal._06_11_cohort_review')


@pytest.fixture
def cohort(tmp_path, monkeypatch, review_module, cfg):
    """Run real cohort aggregation against one synthetic, already processed run."""
    folder = tmp_path / '03-imaging'
    app = xcpd.XcpdReview.__new__(xcpd.XcpdReview)
    app.root, app.config_id = folder, 'test'
    app.hub = folder / 'postprocessing/test'
    app.hub.mkdir(parents=True)
    app.cfg = dict(cfg, repo=str(PIPELINE))
    pair = folder / 'results/synthetic/pair'
    row = dict(finalrow(), source_pair=str(pair), site='999')
    xcpd.save(app.stage_dir(pair) / 'pre_qc.json', dict(config_id='test', rows=[row]))
    app.pairs = lambda: [pair]
    app.merge = lambda rows: rows
    app.verify_final_output_files = lambda row: None
    monkeypatch.setattr(xcpd.XcpdReview, 'completed_study', lambda path: app)
    monkeypatch.setattr(review_module, 'qc_pairs', lambda folder, app: None)
    (folder / 'xcpd.json').write_text('{}')
    flags = folder / 'cohort-iqms/all_IQMs_with_QC_flags_clean.tsv'
    xcpd.tsv(flags, [dict(sub=row['sub'], ses=row['ses'], exclude_mriqc=0)])
    entry = LAB / '🔴07-quality-control/code/06_00_review_cohort.py'

    def run(*args):
        monkeypatch.setattr(sys, 'argv', [str(entry), str(tmp_path), *args])
        runpy.run_path(str(entry), run_name='__main__')

    return app, folder / 'finalization.json', run


@pytest.mark.parametrize('merged', [False, True])
def test_step7_checks_input_before_registering_output(tmp_path, merged):
    from support.start._step_paths import reserve_step, step_path

    entry = '🔴07-quality-control/code/06_00_review_cohort.py'
    if merged:
        with reserve_step(tmp_path, 'Step06', tmp_path / 'Merged batches') as step:
            source = step / 'cohort'
            receipt = source / 'archive-merge.json'
            receipt.parent.mkdir(parents=True)
            receipt.write_text('{}')
    else:
        source = step_path(tmp_path, 'Step05')
        source.mkdir()
    output = tmp_path / 'Cohort review'
    result = cli(entry, tmp_path, 'preview', '--input-dir', tmp_path / 'Other study',
                 '--step-dir', output, success=False)
    assert '--input-dir' in result.stderr and str(source) in result.stderr
    assert not output.exists() and step_path(tmp_path, 'Step07') != output

    result = cli(entry, tmp_path, 'preview', '--input-dir', source, '--step-dir', output, success=False)
    assert 'all_IQMs_with_QC_flags_clean.tsv' in result.stderr
    assert step_path(tmp_path, 'Step07') == output


def test_step7_terminal_preview_and_finalization(cohort, monkeypatch, capsys):
    pytest.importorskip('rich')
    monkeypatch.setattr(sys.stdout, 'isatty', lambda: True)
    monkeypatch.setenv('TERM', 'xterm-256color')
    app, pointer, run = cohort
    run('preview')
    preview = capsys.readouterr().out
    assert 'ADNI Pipeline | Step 07' in preview and '1/1 runs (100%)' in preview
    assert 'Review required' in preview and 'Pending 1' in preview
    assert 'review-preview.tsv' in preview and 'visual_review.tsv' in preview
    assert 'Success' not in preview and not pointer.exists()
    with pytest.raises(SystemExit, match='1'):
        run('finalize', '--cohort-complete')
    failed = capsys.readouterr().out
    assert 'Failed' in failed and 'Success' not in failed and 'Saved to' not in failed
    assert not pointer.exists()
    run('finalize', '--cohort-complete', '--allow-pending')
    text = capsys.readouterr().out
    assert 'Pending runs remain outside clinical eligibility' in text
    assert text.index('Final imaging decisions recorded') < text.index('Success')
    assert 'final_qc_master.tsv' in text and str(pointer) in text
    assert json.loads(pointer.read_text())['pending_reviews'] == 1


def test_step7_terminal_iqms(cohort, monkeypatch, capsys, review_module):
    pytest.importorskip('rich')
    monkeypatch.setattr(sys.stdout, 'isatty', lambda: True)
    monkeypatch.setenv('TERM', 'xterm-256color')
    app, pointer, run = cohort
    pair, = app.pairs()
    sub, ses = 'sub-999S9999', 'ses-M000'
    monkeypatch.setattr(review_module, 'qc_pairs', lambda folder, app: {pair: (sub, ses)})
    xcpd.save(pair / 'pair_metadata.json', dict(ptid='999_S_9999', subject='999S9999',
              execution_session_label='M000', epi_image_id='200', mt1_image_id='100',
              epi_date='2020-02-01', mt1_date='2020-01-04'))
    for modality, name in [('func', 'bold'), ('anat', 'T1w')]:
        path = pair / 'mriqc' / sub / ses / modality / f'{sub}_{ses}_test_{name}.json'
        path.parent.mkdir(parents=True)
        path.write_text('{}')

    original_run = review_module.subprocess.run

    def fit(command, **kwargs):
        if '--execute' not in command:
            return original_run(command, **kwargs)
        flags = pointer.parent / 'cohort-iqms/all_IQMs_with_QC_flags_clean.tsv'
        xcpd.tsv(flags, [dict(sub=sub, ses=ses, qc_status_any='excluded')])
        return review_module.subprocess.CompletedProcess(command, 0, stderr='There were 3 warnings\n')

    monkeypatch.setattr(review_module.subprocess, 'run', fit)
    run('iqms')
    text = capsys.readouterr().out
    assert read(pointer.parent / 'cross-date-pairs.tsv')[0]['interval_days'] == '-28'
    assert '2/2 IQM files (100%)' in text and 'Flagged 1' in text
    assert 'There were 3 warnings' in text and 'Warnings             3' in text
    assert text.index('Cohort MRIQC flags saved') < text.index('Success')


def test_cross_date_report_uses_each_verified_pair_once(tmp_path, review_module, capsys):
    from support.start._events import ExecutionEvents

    events = ExecutionEvents()
    report = tmp_path / 'cross-date-pairs.tsv'
    pairs = {}
    for iid, epi_day, t1_day in [('200', '2020-02-01', '2020-02-01'),
                                 ('201', '2020-01-30', '2020-02-01'),
                                 ('202', '2020-02-29', '2020-02-01')]:
        pair = tmp_path / f'batch {iid}' / 'pair'
        session = f'EPII{iid}T1I100'
        pairs[pair] = ('sub-999S9999', 'ses-' + session)
        xcpd.save(pair / 'pair_metadata.json', dict(ptid='999_S_9999', subject='999S9999',
                  execution_session_label=session, epi_image_id=iid, mt1_image_id='100',
                  epi_date=epi_day, mt1_date=t1_day))
        if iid == '200':
            review_module.report_cross_dates(tmp_path, pairs, events)
            assert not report.exists()
    review_module.report_cross_dates(tmp_path, pairs, events)
    assert '2/3' in capsys.readouterr().out
    assert [(r['epi_image_id'], r['t1_image_id'], r['interval_days']) for r in read(report)] == [
        ('I202', 'I100', '-28'), ('I201', 'I100', '2')]
    before = report.read_bytes()
    review_module.report_cross_dates(tmp_path, dict(reversed(list(pairs.items()))), events)
    assert report.read_bytes() == before
    pairs.pop(pair)
    with pytest.raises(ValueError, match='Inputs differ'):
        review_module.report_cross_dates(tmp_path, pairs, events)


def test_direct_clinical_uses_step4b_participant_evidence(tmp_path):
    from support.pipeline import _preprocessing_inputs as inputs
    from support.start._imaging import phase_checks
    from support.start._step_paths import step_path
    from support.start._study import STEP2_DIR, STEP3_DIR
    from test_clinical_validation import fixture

    study = tmp_path / 'study'
    tables = study_inputs(study)
    write(tables / 'MAYO_GO2.csv', [mayo_phase_row('200', 'PA')])
    make_existing_original(tmp_path, study / STEP2_DIR)
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    assert not (study / STEP3_DIR / 'dataset_description.json').exists()
    record, files = inputs.step3_inputs(study / STEP3_DIR, None, 'on')
    runtime = study / '03-imaging'
    runtime.mkdir()
    receipt = settings(runtime / inputs.MANIFEST, record)
    plan, = record['plans']
    settings(runtime / 'cohort.json', dict(receipt=str(receipt), sha256=sha(receipt), epi_keys=[plan['epi_key']]))
    for name, content in files.items():
        path = runtime / inputs.IMAGE_DIR / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(content)
    for folder in ('Step01_selection', STEP2_DIR, 'collections'):
        (study / folder).rename(tmp_path / folder)
    (study / 'LONI_download').rename(tmp_path / 'LONI_download')
    pair = ('sub-999S9999', 'ses-EPII200T1I100')
    checks = phase_checks(runtime, {'pair': pair})
    assert checks[pair][2]['phase_qc_status'] == 'match'

    included, _, dx, pt = fixture(tmp_path)
    row = dict(read(included)[0], sub='sub-999S9999', ses='ses-EPII200T1I100')
    master = tmp_path / 'final_qc_master.tsv'
    xcpd.tsv(master, [row])
    xcpd.tsv(tmp_path / 'final_included_runs.tsv', [row])
    xcpd.tsv(tmp_path / 'clinical_scan_links.tsv', [dict(row, Image_ID='200', Scan_Date='2020-01-01')])
    settings(tmp_path / 'summary.json', dict(cohort_finalization_deferred=False))
    dx.rename(tmp_path / 'DXSUM.csv')
    pt.rename(tmp_path / 'PTDEMOG.csv')
    absence = tmp_path / 'absence.csv'
    absence.write_text('IMAGE_ID,PTID,MRI_STUDY_DATE,ST_STATUS,EVIDENCE_REF\n')
    args = ('🔴07-quality-control/code/06_00_review_cohort.py', study, 'clinical', '--final-qc', master,
            '--tables', tmp_path, '--st-absence', absence)
    cli(*args)
    row, = read(step_path(study, 'Step07') / 'inclusion/inclusion_audit.tsv')
    assert row['MRI_AGE_YEARS'] == '70.0' and row['SOURCE_QC_STATUS'] == 'pass'
    assert row['INCLUSION_STATUS'] == 'eligible'
    cli(*args)
    target = step_path(study, 'Step07') / '999_S_9999'
    record = target / '999_S_9999_quality_control.json'
    assert list(target.glob('*.json')) == [record]
    legacy = record.rename(target / 'subject.json')
    saved = legacy.read_bytes()
    cli(*args)
    assert legacy.read_bytes() == saved and not record.exists()
    (study / STEP3_DIR / 'sub-999S9999/sub-999S9999_mapping.json').write_text('{}')
    assert 'changed' in cli(*args, success=False).stderr.lower()


def test_step7_terminal_clinical_audit(tmp_path, monkeypatch, capsys):
    from test_final_inclusion import fixture

    pytest.importorskip('rich')
    monkeypatch.setattr(sys.stdout, 'isatty', lambda: True)
    monkeypatch.setenv('TERM', 'xterm-256color')
    qc, _, absence = fixture(tmp_path)
    master = tmp_path / 'final_qc_master.tsv'
    master.write_text((tmp_path / 'included.tsv').read_text())
    (tmp_path / 'final_included_runs.tsv').write_text(master.read_text())
    (tmp_path / 'summary.json').write_text(json.dumps(dict(cohort_finalization_deferred=False)))
    (tmp_path / 'dx.csv').rename(tmp_path / 'DXSUM.csv')
    (tmp_path / 'pt.csv').rename(tmp_path / 'PTDEMOG.csv')
    script = LAB / '🔴07-quality-control/code/06_00_review_cohort.py'
    args = [script, tmp_path, 'clinical', '--final-qc', master, '--source-qc', qc,
            '--tables', tmp_path, '--scan-links', tmp_path / 'links.csv', '--st-absence', absence]
    monkeypatch.setattr(sys, 'argv', list(map(str, args)))
    runpy.run_path(str(script), run_name='__main__')
    text = capsys.readouterr().out
    assert text.count('1/1 runs (100%)') == 2
    assert 'Eligible 1' in text and 'ANALYSIS_READY=False' in text and 'inclusion_audit.tsv' in text
    assert 'Success' in text
    runpy.run_path(str(script), run_name='__main__')
    assert 'Existing inclusion records verified' in capsys.readouterr().out


def test_preview_then_review_small_site_and_finalize(cohort, capsys):
    app, pointer, run = cohort
    visual = app.hub / 'visual_review.tsv'
    report = app.hub / 'review-preview.tsv'
    run('preview')
    assert 'Pending reviews: 1/1' in capsys.readouterr().out
    assert read(report)[0]['euler_qc_status'] == 'insufficient_reference'
    assert read(report)[0]['provisional_status'] == 'pending_review'
    review, = xcpd.table(visual)
    assert 'anatomical_insufficient_reference' in review['review_reason']
    review.update(visual_qc_status='pass', reviewer='Reviewer A', review_date='2026-11-19')
    xcpd.tsv(visual, [review])
    revision = sha(visual)
    with pytest.raises(SystemExit, match='1'):
        run('finalize', '--cohort-complete')
    assert '--allow-pending' in capsys.readouterr().err
    assert not pointer.exists() and not (app.hub / 'finalizations').exists()
    assert sha(app.hub / 'manual_review_history' / (revision + '.tsv')) == revision
    review.update(euler_visual_qc_status='pass', euler_visual_qc_reason='Reviewed surfaces and registration')
    xcpd.tsv(visual, [review])
    run('preview')
    assert read(report)[0]['provisional_status'] == 'include'
    assert xcpd.table(visual)[0]['reviewer'] == 'Reviewer A'
    assert not pointer.exists() and not (app.hub / 'finalizations').exists()
    run('finalize', '--cohort-complete')
    receipt = json.loads(pointer.read_text())
    master = Path(receipt['final_qc'])
    assert sha(master) == receipt['sha256'] and receipt['pending_reviews'] == 0
    assert len(read(master.with_name('final_included_runs.tsv'))) == 1
    for command in [('preview',), ('finalize', '--cohort-complete')]:
        with pytest.raises(SystemExit, match='1'):
            run(*command)
        assert json.loads(pointer.read_text()) == receipt and sha(master) == receipt['sha256']


def test_intentional_deferral_keeps_pending_runs_out_of_inclusion(cohort):
    app, pointer, run = cohort
    with pytest.raises(SystemExit, match='2'):
        run('preview', '--allow-pending')
    run('finalize', '--cohort-complete', '--allow-pending')
    receipt = json.loads(pointer.read_text())
    assert receipt['pending_reviews'] == 1 and receipt['allow_pending'] is True
    master = Path(receipt['final_qc'])
    assert read(master)[0]['final_qc_status'] == 'pending_review'
    assert read(master.with_name('final_included_runs.tsv')) == []


@pytest.mark.parametrize('direction,decision,expected', [
    ('PA', '', 'include'), ('Indeterminate', '', 'include'), (None, '', 'include'),
    ('AP', 'pass', 'include'), ('AP', 'fail', 'exclude'), ('AP', 'pending', 'pending_review'),
])
def test_phase_review_from_bound_json_to_final_inclusion(cohort, review_module, monkeypatch, direction, decision, expected):
    from openpyxl import load_workbook

    app, pointer, run = cohort
    folder, study = pointer.parent, pointer.parent.parent
    tables = study_inputs(study)
    mayo = tables / 'MAYO_GO2.csv'
    if direction is None:
        mayo.unlink()
    else:
        write(mayo, [mayo_phase_row('200', direction)])
    make_existing_original(study, study / 'nifti_from_dicom')
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    # Even explicit recovery must leave an existing, conflicting JSON direction untouched.
    options = ['--mayo-qc', mayo] if decision == 'fail' else []
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    cli('🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', study, *options)
    receipt = study / 'Step04A_preparation/binding/07.binding-receipt.json'
    plan, = json.loads((receipt.parent / '05.execution-plans.json').read_text())
    settings(folder / 'cohort.json', dict(receipt=receipt, sha256=sha(receipt), epi_keys=[plan['epi_key']]))
    pair, = app.pairs()
    sub, ses = 'sub-' + plan['subject'], 'ses-' + plan['session']
    monkeypatch.setattr(review_module, 'qc_pairs', lambda folder, app: {pair: (sub, ses)})
    pre = app.stage_dir(pair) / 'pre_qc.json'
    data = xcpd.load(pre)
    data['rows'][0].update(sub=sub, ses=ses, ptid=plan['ptid'], epi_image_id='200', mt1_image_id='100')
    xcpd.save(pre, data)
    xcpd.tsv(folder / 'cohort-iqms/all_IQMs_with_QC_flags_clean.tsv', [dict(sub=sub, ses=ses, exclude_mriqc=0)])
    visual, preview = app.hub / 'visual_review.tsv', app.hub / 'review-preview.tsv'
    run('preview')
    review, = xcpd.table(visual)
    status = {'AP': 'mismatch', 'PA': 'match'}.get(direction, 'not_comparable')
    assert review['phase_qc_status'] == status and review['phase_json_direction'] == 'j'
    assert read(preview)[0]['epi_image_id'] == '200' and read(preview)[0]['mt1_image_id'] == '100'
    review.update(visual_qc_status='pass', euler_visual_qc_status='pass', euler_visual_qc_reason='Surface review',
                  reviewer='Reviewer A', review_date='2026-11-19')
    xcpd.tsv(visual, [review])
    if decision:
        with pytest.raises(SystemExit):
            run('finalize', '--cohort-complete')
        assert not pointer.exists()
        assert read(preview)[0]['reason'] == 'phase_encoding_mismatch_review_pending'
        assert read(preview)[0]['phase_expected_direction'] == 'j-'
        sheet = load_workbook(study / 'Step07_quality-control_❌fail/pipeline_errors.xlsx')['Errors']
        headers, *rows = sheet.values
        assert any(r['Status'] == 'Held' and r['EPI Image ID'] == '200' and 'Mayo AP (j-)' in r['Reason']
                   for r in (dict(zip(headers, row)) for row in rows))
        review.update(phase_review_status='pass', phase_review_reason=' ')
        xcpd.tsv(visual, [review])
        run('preview')
        assert read(preview)[0]['provisional_status'] == 'pending_review'
        review.update(phase_review_status=decision, phase_review_reason='Reviewed acquisition evidence')
        xcpd.tsv(visual, [review])
    if direction == 'PA':
        # The binding pins participant evidence, not the original Mayo CSV.
        mayo.unlink()
        run('preview')
        pairing = Path(json.loads(receipt.read_text())['inputs']['pairing_receipt']['path'])
        record = Path(json.loads(pairing.read_text())['inputs']['verification']['path'])
        original = record.read_bytes()
        record.write_bytes(original + b'\n')
        with pytest.raises(SystemExit):
            run('finalize', '--cohort-complete')
        assert not pointer.exists()
        record.write_bytes(original)
    flags = ['--allow-pending'] if decision == 'pending' else []
    run('finalize', '--cohort-complete', *flags)
    master = Path(json.loads(pointer.read_text())['final_qc'])
    row, = read(master)
    assert row['phase_qc_status'] == status and row['final_qc_status'] == expected
    assert row['phase_review_status'] == decision
    assert bool(read(master.with_name('final_included_runs.tsv'))) == (expected == 'include')
    assert bool(read(master.with_name('final_included_sessions.tsv'))) == (expected == 'include')


def test_changed_review_is_not_overwritten(cohort, monkeypatch):
    app, pointer, run = cohort
    run('preview')
    visual = app.hub / 'visual_review.tsv'
    original = type(app).aggregate

    def concurrent_edit(staged, **kwargs):
        rows = original(staged, **kwargs)
        visual.write_text('concurrent human revision')
        return rows

    monkeypatch.setattr(type(app), 'aggregate', concurrent_edit)
    with pytest.raises(SystemExit, match='1'):
        run('finalize', '--cohort-complete', '--allow-pending')
    assert not pointer.exists() and visual.read_text() == 'concurrent human revision'


def test_preprocessing_needs_bids_or_an_explicit_binding(tmp_path):
    bindings = tmp_path / '02-bids'
    for name in ('revised-binding', 'binding'):
        receipt = bindings / name / '07.binding-receipt.json'
        receipt.parent.mkdir(parents=True)
        receipt.write_text('{}')
        result = cli('🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py', tmp_path, '--dry-run', success=False)
        assert '--binding' in result.stderr and '--bids' in result.stderr
        assert not (tmp_path / '03-imaging').exists()
