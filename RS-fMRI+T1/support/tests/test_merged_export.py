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
from support.start._step_paths import processing_subject, register_processing, register_step, selected_data, step_path, study_folders
from support.start import _subject_outputs
from support.pipeline._xcpd_review import XcpdReview

QC = '🔴07-quality-control/code/06_00_review_cohort.py'


def make_batch(tmp, iid, *, separate=False, software=False):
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
    prepare = '🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py'
    cli(prepare, study)
    if separate:
        cli(prepare, study)
        assert not (study / STEP3_DIR / 'adni_verification.json').exists()
    receipt = study / 'Step04A_preparation/binding/07.binding-receipt.json'
    plan, = json.loads((receipt.parent / '05.execution-plans.json').read_text())
    if separate:
        with processing_subject(plan['ptid']):
            imaging = register_processing(study, 'Step04B', study / 'Preprocessed scans')
            post = register_processing(study, 'Step05', study / 'Denoised scans')
    else:
        imaging = study / '03-imaging'
    put(imaging / 'cohort.json', dict(receipt=str(receipt), sha256=sha(receipt), epi_keys=[plan['epi_key']]))
    _, _, original = study_fixture(work, approved=False, study=study, plan=plan, separate=separate)
    if separate:
        pair, = (imaging / 'results').glob('*/*')
        executions = {}
        if software:
            for tool, version, tag in [('fmriprep', '25.2.7', '25.2.7'), ('mriqc', '24.1.0.dev0', '24.0.2')]:
                path, = (imaging / 'cases').glob(f'*/runs/*/logs/*_{tool}_*/run.json')
                record = json.loads(path.read_text())
                record['image'] = dict(tag=f'nipreps/{tool}:{tag}', resolved=f'nipreps/{tool}@sha256:' + 'a' * 64)
                record['docker'] = dict(desktop='4.90.0', engine='29.7.2', cli='29.6.0')
                record['command'] = ['private-path']
                put(path, record)
                executions[tool] = dict(record=str(path), sha256=sha(path))
                put(pair / tool / 'dataset_description.json', dict(Name=tool, BIDSVersion='1.10.0',
                    DatasetType='derivative', GeneratedBy=[dict(Name=tool, Version=version)]))
            meta = json.loads((pair / 'pair_metadata.json').read_text())
            meta['execution_identity'] = {k: json.loads(Path(v['record']).read_text()) for k, v in executions.items()}
            put(pair / 'pair_metadata.json', meta)
            stem = f"sub-{plan['subject']}_ses-{plan['session']}"
            put(pair / 'fmriprep/sourcedata/freesurfer' / stem / 'scripts/build-stamp.txt',
                'freesurfer-linux-ubuntu22_x86_64-7.3.2-20220804-6354275')
        files = {str(f.relative_to(pair)): sha(f) for folder in ('mriqc', 'fmriprep')
                 for f in (pair / folder).rglob('*') if f.is_file()}
        case = dict(plan, pair=str(pair), status='published', artifacts_sha256=files,
                    metadata_sha256=sha(pair / 'pair_metadata.json'))
        if software:
            case['executions'] = executions
        _subject_outputs.preprocessing(imaging, {'acquisitions': [case]}, {}, persist=True)
        app = XcpdReview.completed_study(post / 'xcpd.json')
        rows = app.merge(json.loads((app.stage_dir(pair) / 'pre_qc.json').read_text())['rows'])
        if software:
            attempt = Path(rows[0]['xcpd_attempt'])
            path = attempt / 'execution.json'
            record = json.loads(path.read_text())
            record.update(docker=dict(desktop=None, engine='29.8.0', cli='29.8.0'),
                          image=dict(tag='pennlinc/xcp_d:26.2.0', resolved=app.cfg['image']))
            put(path, record)
            validation = attempt / 'output_validation.json'
            put(validation, dict(json.loads(validation.read_text()), xcpd_version='26.2.0'))
            ready = app.stage_dir(pair) / 'archive_ready.json'
            receipt = json.loads(ready.read_text())
            for source in (path, validation):
                receipt['evidence'][str(source.relative_to(ready.parents[2]))] = sha(source)
            put(ready, receipt)
            rows = app.merge(json.loads((app.stage_dir(pair) / 'pre_qc.json').read_text())['rows'])
        _subject_outputs.postprocessing(post, app, [(pair, rows)], persist=True)
    return study, sha(original)


def clinical_sources(study):
    defaults = study_folders(study)
    tables = defaults.tables
    tables.mkdir(parents=True, exist_ok=True)
    _, _, dx, pt = clinical_fixture(study.parent)
    shutil.copyfile(dx, tables / 'DXSUM.csv')
    shutil.copyfile(pt, tables / 'PTDEMOG.csv')
    evidence = defaults.review / 'confirmed-st-absence.csv'
    evidence.parent.mkdir(exist_ok=True)
    csv_write(evidence, [dict(IMAGE_ID='202', PTID='999_S_9999', MRI_STUDY_DATE='2020-01-01',
                              ST_STATUS='confirmed_absent', EVIDENCE_REF='synthetic')])


def review_cohort(dest, ids, *, archived=False):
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
    if archived:
        assert not study_folders(dest).tables.exists() and not study_folders(dest).review.exists()
    else:
        clinical_sources(dest)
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
                record = selected_data(study) / '07.run-manifest.json'
                record.write_text('{}')
                (study / 'collections/EPI.csv').unlink()
        if workspace:
            clinical_sources(study)
            assert not (study / STEP3_DIR / 'dataset_description.json').exists()
        archive('pack', study, '--output', target, *(['--include-clinical'] if workspace else []))
        assert [p.name for p in target.iterdir()] == ['999_S_9999.zip']
        archive('verify', target / '999_S_9999.zip' if workspace else target)
        if workspace:
            assert not (study / '03-imaging').exists()
            for label in ('Preprocessed scans', 'Denoised scans'):
                assert [path.name for path in (study / label).iterdir()] == ['999_S_9999']
                task = 'preprocessing' if label == 'Preprocessed scans' else 'postprocessing'
                record = f'999_S_9999_{task}.json'
                assert (study / label / '999_S_9999' / record).is_file()
        sets.append(target)
        study.rename(study.with_name('offline'))
    dest = tmp_path / 'merged cohort'
    if workspace:
        dest.mkdir()
        standalone = [folder / '999_S_9999.zip' for folder in sets]
        archive('verify', *standalone)
        archive('merge', *standalone, '--step-dir', dest / 'Combined visits')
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
    review_cohort(dest, ids, archived=workspace)
    result = export(dest)
    assert result.returncode == 0, result.stdout + result.stderr
    fc, = (out / 'analysis').rglob('fc.tsv')
    assert 'EPII200T1I100' in fc.parts and sha(fc) == hashes['200']
    assert {p.name for p in (out / 'analysis').glob('*/tsv/*/*') if p.is_dir()} == {'EPII200T1I100'}
    assert 'already_exported' in export(dest).stdout
    for directory, step, task in [(cohort / 'archive-records', 'Step06', 'merge'),
                                  (step_path(dest, 'Step07'), 'Step07', 'quality_control'),
                                  (out, 'Step08', 'export')]:
        path = directory / '999_S_9999' / f'999_S_9999_{task}.json'
        assert list(path.parent.glob('*.json')) == [path]
        record = json.loads(path.read_text())
        assert record['subject'] == '999_S_9999' and record['step'] == step
    assert not (dest / 'shared-metadata').exists() and not (cohort / 'shared-metadata').exists()
    # A later export can add a format to an existing participant record.
    old = path.rename(path.with_name('subject.json'))
    verify_bids_subset(dest, cohort / 'bids')
    assert not path.exists() and 'bids' in json.loads(old.read_text())['actions']
    dx = (cohort / 'archived-clinical' if workspace else study_folders(dest).tables) / 'DXSUM.csv'
    dx.write_text(dx.read_text() + '\n')
    assert export(dest).returncode != 0 and sha(fc) == hashes['200']
    assert export(dest, '--format', 'bids').returncode != 0


def verify_bids_subset(study, source):
    result = export(study, '--format', 'bids')
    assert result.returncode == 0, result.stdout + result.stderr
    root, = (step_path(study, 'Step08') / 'analysis').glob('*/bids')
    data = json.loads((root / 'sub-999S9999/sub-999S9999_mapping.json').read_text())
    assert set(data) == {'SubjectID', 'BIDSSubjectID', 'Sessions'}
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


def test_documented_skips_do_not_hide_reviewable_participants(tmp_path):
    study, _ = make_batch(tmp_path, '200', separate=True)
    backups = tmp_path / 'backups'
    archive('pack', study, '--output', backups)
    other = tmp_path / 'other' / study.name
    tables = study_inputs(other)
    original = other / STEP2_DIR
    make_existing_original(tmp_path / 'other-fixture', original)

    def rename(value):
        return value.replace('9999', '9998').replace('200', '205').replace('100', '105')

    for path in [*tables.glob('*.csv'), *(other / 'collections').glob('*.csv'), *original.rglob('*.json')]:
        path.write_text(rename(path.read_text()))
    for path in original.glob('*/*/*'):
        path.rename(path.with_name(rename(path.name)))
    (original / '999_S_9999').rename(original / '999_S_9998')
    bold, = original.glob('*/EPI/*.json')
    sidecar = json.loads(bold.read_text())
    del sidecar['SliceTiming']
    put(bold, sidecar)
    cli('🔴01-selection/code/01_00_select_scans.py', other)
    cli('🔴03-bids/code/02_00_prepare_bids.py', other)
    cli('🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py', other)
    archive('pack', other, '--output', backups)
    first = backups / '999_S_9999.zip'
    second = backups / '999_S_9998.zip'
    assert set(backups.iterdir()) == {first, second}
    study.rename(study.with_name('offline'))
    other.rename(other.with_name('offline'))
    with ZipFile(second) as bundle:
        manifest = json.loads(bundle.read('manifest.json'))
        assert manifest['pairs'][0]['status'] == 'skipped'
        assert manifest['pairs'][0]['phase_qc_reason'] == 'Missing SliceTiming'
    archive('verify', backups)
    merged = tmp_path / 'new-study'
    archive('merge', second, first, '--output', merged)
    receipt = json.loads((merged / 'archive-merge.json').read_text())
    assert receipt['participants'] == 2 and receipt['imaging_review'] == 'pending_review'
    assert len(read(merged / 'bids_session_mapping.tsv')) == 2
    review = json.loads((merged / '03-imaging/merged-review.json').read_text())
    assert list(review['pairs']) == ['results/999_S_9999/EPII200T1I100']
    assert set(json.loads((merged / 'bids/adni_verification.json').read_text())['sources']) == {'200', '205'}


def test_software_evidence_survives_standalone_zip_and_merge(tmp_path):
    study, _ = make_batch(tmp_path, '200', separate=True, software=True)
    pre = study / 'Preprocessed scans/999_S_9999/999_S_9999_preprocessing.json'
    post = study / 'Denoised scans/999_S_9999/999_S_9999_postprocessing.json'
    inputs = json.loads(pre.read_text())['sessions'][0]['software']
    tools = json.loads(post.read_text())['sessions'][0]['software']
    assert inputs['mriqc']['version'] == '24.1.0.dev0'
    assert inputs['mriqc']['image']['tag'] == 'nipreps/mriqc:24.0.2'
    assert inputs['fmriprep']['image']['sha256'] == 'a' * 64
    assert inputs['freesurfer']['version'] == '7.3.2'
    assert inputs['freesurfer']['image'] == inputs['fmriprep']['image']
    assert inputs['fmriprep']['docker']['cli'] == '29.6.0'
    assert all(tools[k] == v for k, v in inputs.items())
    assert tools['xcpd']['version'] == '26.2.0' and tools['xcpd']['docker']['engine'] == '29.8.0'
    assert len(tools['xcpd']['image']['sha256']) == 64
    assert 'private-path' not in json.dumps(tools)
    output = tmp_path / 'backup'
    archive('pack', study, '--output', output)
    package = output / '999_S_9999.zip'
    with ZipFile(package) as z:
        assert z.read('evidence/Step04B/999_S_9999_preprocessing.json') == pre.read_bytes()
        assert z.read('evidence/Step05/999_S_9999_postprocessing.json') == post.read_bytes()
    study.rename(study.with_name('offline'))
    archive('verify', package)
    root = tmp_path / 'restored'
    archive('merge', package, '--output', root)
    evidence = root / 'archive-records/999_S_9999/source-0001/evidence'
    assert json.loads((evidence / 'Step05/999_S_9999_postprocessing.json').read_text())['sessions'][0]['software'] == tools


def test_legacy_processing_records_in_zip(tmp_path):
    from support.workflow._archive_files import encoded
    from hashlib import sha256

    study, _ = make_batch(tmp_path, '200', separate=True)
    target = tmp_path / 'backups'
    archive('pack', study, '--output', target)
    path = target / '999_S_9999.zip'
    with ZipFile(path) as bundle:
        files = {name: bundle.read(name) for name in bundle.namelist()}
    data = json.loads(files.pop('manifest.json'))
    for step, task in [('Step04B', 'preprocessing'), ('Step05', 'postprocessing')]:
        current = f'evidence/{step}/999_S_9999_{task}.json'
        old = f'evidence/{step}/subject.json'
        entry = data['files'].pop(current)
        assert entry['member'] == current
        data['files'][old] = dict(entry, member=old)
        files[old] = files.pop(current)
    with ZipFile(path, 'w') as bundle:
        for name, raw in files.items():
            bundle.writestr(name, raw)
        manifest = encoded(data)
        bundle.writestr('manifest.json', manifest)
        bundle.comment = sha256(manifest).hexdigest().encode()
    archive('verify', path)
    merged = tmp_path / 'legacy-merge'
    archive('merge', path, '--output', merged)
    assert (merged / 'archive-records/999_S_9999/999_S_9999_merge.json').is_file()


def test_zip_rejects_a_rewritten_processing_profile_or_completion_record(tmp_path):
    from hashlib import sha256
    from support.workflow._archive_files import encoded

    study, _ = make_batch(tmp_path, '200', separate=True)
    target = tmp_path / 'backups'
    archive('pack', study, '--output', target)
    path = target / '999_S_9999.zip'
    with ZipFile(path) as bundle:
        payload = {name: bundle.read(name) for name in bundle.namelist()}
    original = payload.pop('manifest.json')
    assert 'evidence/Step04B/999_S_9999_preprocessing.json' in payload
    assert 'evidence/Step05/999_S_9999_postprocessing.json' in payload
    assert not any(name.endswith('/subject.json') for name in payload)
    for fault in ('policy', 'receipt', 'missing', 'participant', 'wrong_filename', 'conflict'):
        data = json.loads(original)
        files = data['files']
        body = dict(payload)
        if fault == 'policy':
            data['processing']['ProcessingSettings']['XCPD']['random_seed'] += 1
        elif fault == 'receipt':
            data['review'][0]['receipt_sha256'] = '0' * 64
        elif fault == 'missing':
            key, = [name for name in files if name.endswith('/output_manifest.json')]
            member = files.pop(key)['member']
            del body[member]
        elif fault in ('wrong_filename', 'conflict'):
            name = 'evidence/Step05/999_S_9999_postprocessing.json'
            other = 'evidence/Step05/' + ('999_S_9998_postprocessing.json' if fault == 'wrong_filename'
                                          else 'subject.json')
            files[other] = dict(files[name])
            if fault == 'wrong_filename':
                del files[name]
        else:
            entry = files['evidence/Step05/999_S_9999_postprocessing.json']
            record = json.loads(body[entry['member']])
            record['subject'] = '999_S_9998'
            raw = encoded(record)
            entry.update(sha256=sha256(raw).hexdigest(), size=len(raw))
            body[entry['member']] = raw
        with ZipFile(path, 'w') as bundle:
            for name, raw in body.items():
                bundle.writestr(name, raw)
            manifest = encoded(data)
            bundle.writestr('manifest.json', manifest)
            bundle.comment = sha256(manifest).hexdigest().encode()
        reason = archive('verify', path, fail=True)
        assert any(text in reason.lower() for text in ('participant', 'policy', 'receipt', 'evidence')), reason
        output = tmp_path / fault
        archive('merge', path, '--output', output, fail=True)
        assert not output.exists()


def test_independent_pack_and_direct_review_after_output_removal(tmp_path):
    from importlib import import_module
    from support.start._step_paths import processing_path
    from support.workflow._archive_review import subject_review

    study, original = make_batch(tmp_path, '200', separate=True)
    # A neighboring subject without a valid mapping or imaging record is irrelevant to the selection.
    put(study / STEP3_DIR / 'sub-999S9998/sub-999S9998_mapping.json', {'invalid': True})
    other = step_path(study, 'Step04B') / '999_S_9998/.execution/Step04B'
    put(other / 'output.json', dict(step='Step04B', public_folder='Preprocessed scans', subject='999_S_9998'))
    put(other / 'cohort.json', {'invalid': True})
    archive('pack', study, '--subject', '999_S_9999', '--output', tmp_path / 'selected')
    archive('verify', tmp_path / 'selected/999_S_9999.zip')
    with ZipFile(tmp_path / 'selected/999_S_9999.zip') as package:
        assert all(b'999_S_9998' not in package.read(name) for name in package.namelist())
    shutil.rmtree(other.parents[1])
    shutil.rmtree(study / STEP3_DIR / 'sub-999S9998')
    review = register_step(study, 'Step07')
    app, identities, phases = subject_review(study, review_dir=review)
    pair, = identities
    assert identities[pair] == ('sub-999S9999', 'ses-EPII200T1I100')
    assert phases and app.sources[pair] == app.config_id
    assert app.stage_dir(pair).is_relative_to(review)
    tables = import_module('🔴08-export.code._05_01_analysis_tables')
    _, sources, _, _ = tables.cohort_sources(processing_path(study, 'Step04B'))
    assert sources == app.sources
    original_post = processing_path(study, 'Step05')
    stage = XcpdReview.completed_study(original_post / 'xcpd.json').stage_dir(pair)
    entry, = json.loads((stage / 'archive_ready.json').read_text())['runs']
    allowed = {tables.s10.key(entry): dict(entry, final_qc_status='include', config_id=app.config_id)}
    dest = tmp_path / 'export'
    tables.pair_export(pair.resolve(), app.config_id, dest, 'tsv', eligible=allowed,
                       approval=dict(review=app.config_id, runs=[tables.s10.run_key(entry)]),
                       post=stage.parents[1])
    fc, = dest.rglob('fc.tsv')
    assert sha(fc) == original
    assert not (study / 'shared-metadata').exists()
