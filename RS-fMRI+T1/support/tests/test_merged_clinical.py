import csv
from importlib import import_module
import json
from pathlib import Path

import pytest

from support.pipeline import _scan_age as age
from support.pipeline._shared import finish, sha, write
from support.workflow import _archive_review


def fixture(tmp_path, monkeypatch):
    study = tmp_path / 'study'
    (study / 'metadata').mkdir(parents=True)
    (study / '03-imaging').mkdir()
    (study / '03-imaging/merged-review.json').write_text('{}')
    (study / 'metadata/bids_session_mapping.tsv').write_text('mapping\n')
    mapping = {}
    files = {}
    for number, image in [(1, '901'), (2, '902')]:
        root = study / 'archive-records' / f'batch-{number:04d}'
        source = root / 'cohort_metadata/evidence'
        qdir = source / '01-selection/source-qc'
        qdir.mkdir(parents=True)
        write(qdir / 'image_qc.tsv', [dict(PTID='999_S_0001', IMAGE_ID=image, MRI_STUDY_DATE='2020-01-01',
              MODALITY='EPI', SOURCE_QC_STATUS='pass')])
        finish(qdir, 'source_qc_v1', {}, {})
        write(source / 'scan-age.tsv', [dict(PTID='999_S_0001', IMAGE_ID=image, MRI_STUDY_DATE='2020-01-01',
              Age='70', Phase='ADNI3', SERIES_UID='1.2', collection_file='source.csv', collection_row='1')], age.AGE_FIELDS)
        session = f'ses-EPII{image}T1I800'
        member = root / '999_S_0001/bids/sourcedata/sub-999S0001.json'
        member.parent.mkdir(parents=True)
        member.write_text(json.dumps(dict(SubjectID='999_S_0001', BIDSSubjectID='sub-999S0001',
                                         Sessions=[dict(SessionID=session, FMRI=dict(ImageID=image, StudyDate='2020-01-01'))])))
        mapping['sub-999S0001', session] = dict(subject_id='999_S_0001', epi_image_id='I'+image, epi_date='2020-01-01')
        for p in [member, source/'scan-age.tsv', qdir/'image_qc.tsv', qdir/'artifact.json']:
            files[str(p.relative_to(study))] = sha(p)
    (study / 'metadata/archive-merge.json').write_text(json.dumps(dict(imaging_review='pending_review', files=files)))
    monkeypatch.setattr(_archive_review, 'merged_mapping', lambda root: mapping)
    monkeypatch.setattr(age, 'validate_participant', lambda data: None)
    return study


def test_merged_inputs_verify_filter_and_repeat(tmp_path, monkeypatch):
    study = fixture(tmp_path, monkeypatch)
    folder = tmp_path / 'output'
    ages, qc = age.merged_inputs(study, folder)
    assert {r['IMAGE_ID'] for r in age.read(ages)} == {'901', '902'}
    assert {r['IMAGE_ID'] for r in age.read(qc / 'image_qc.tsv')} == {'901', '902'}
    assert age.verify_bundle(qc, 'source_qc_v1')['inputs_sha256']
    assert age.merged_inputs(study, folder) == (ages, qc)
    original = study / 'archive-records/batch-0001/cohort_metadata/evidence/scan-age.tsv'
    original.write_text(original.read_text() + '\n')
    with pytest.raises(ValueError, match='evidence changed'):
        age.merged_inputs(study, folder)


def test_missing_batch_evidence_is_not_promoted(tmp_path, monkeypatch):
    study = fixture(tmp_path, monkeypatch)
    receipt = study / 'metadata/archive-merge.json'
    record = json.loads(receipt.read_text())
    del record['files']['archive-records/batch-0002/cohort_metadata/evidence/scan-age.tsv']
    receipt.write_text(json.dumps(record))
    with pytest.raises(ValueError, match='Missing archived scan-age'):
        age.merged_inputs(study, tmp_path / 'output')
    _, qc = age.merged_inputs(study, tmp_path / 'override', need_age=False)
    assert qc.is_dir()


def test_selection_age_uses_selected_source_row(tmp_path, monkeypatch):
    files = {}
    def table(name, rows):
        path = tmp_path / name
        write(path, rows)
        return dict(path=str(path), sha256=sha(path))
    files['collection_a'] = table('collection.csv', [dict(Age='71'), dict(Age='72')])
    rows = table('rows.tsv', [dict(PTID='999_S_0001', IMAGE_ID='901', MRI_STUDY_DATE='2020-01-01', MODALITY='EPI',
                                   SOURCE_FILE=files['collection_a']['path'], SOURCE_ROW='2', SEARCH_PHASE='ADNI3'),
                              dict(PTID='999_S_0001', IMAGE_ID='999', MRI_STUDY_DATE='2020-01-01', MODALITY='EPI',
                                   SOURCE_FILE=files['collection_a']['path'], SOURCE_ROW='1', SEARCH_PHASE='ADNI3')])
    candidates = table('candidates.tsv', [dict(PTID='999_S_0001', IMAGE_ID='901', MRI_STUDY_DATE='2020-01-01',
                                               MODALITY='EPI', SERIES_UID='1.2', PAIR_SELECTED='True'),
                                          dict(PTID='999_S_0001', IMAGE_ID='998', MRI_STUDY_DATE='2020-01-01',
                                               MODALITY='EPI', SERIES_UID='', PAIR_SELECTED='False')])
    receipt = tmp_path / 'receipt.json'
    receipt.write_text('{}')
    proof = dict(inputs=files, outputs=dict(rows=rows, candidates=candidates))
    monkeypatch.setattr(age, 'study_selection', lambda study: receipt)
    monkeypatch.setattr(age, 'selection_receipt', lambda study, selected: (receipt, proof))
    monkeypatch.setattr(age, 'selected_rows', lambda proof: [r for r in age.read(proof['outputs']['candidates']['path']) if r['PAIR_SELECTED'] == 'True'])
    monkeypatch.setattr(age, 'pair_mapping', lambda proof, rows: None)
    target = tmp_path / 'scan-age.tsv'
    assert age.write_scan_ages(tmp_path, target) == target
    row, = age.read(target)
    assert row['Age'] == '72' and row['collection_row'] == '2' and row['SERIES_UID'] == '1.2'
    assert age.write_scan_ages(tmp_path, target) == target


def test_batch_filter_and_conflicting_age(tmp_path, monkeypatch):
    study = fixture(tmp_path, monkeypatch)
    receipt = study / 'metadata/archive-merge.json'
    record = json.loads(receipt.read_text())
    path = study / 'archive-records/batch-0001/cohort_metadata/evidence/scan-age.tsv'
    rows = age.read(path)
    rows.append(dict(rows[0], IMAGE_ID='902', Age='99'))
    write(path, rows, age.AGE_FIELDS)
    record['files'][str(path.relative_to(study))] = sha(path)
    receipt.write_text(json.dumps(record))
    result, _ = age.merged_inputs(study, tmp_path / 'first')
    assert {r['Age'] for r in age.read(result)} == {'70'}
    rows.append(dict(rows[0], Age='99'))
    write(path, rows, age.AGE_FIELDS)
    record['files'][str(path.relative_to(study))] = sha(path)
    receipt.write_text(json.dumps(record))
    with pytest.raises(ValueError, match='Conflicting archived scan-age'):
        age.merged_inputs(study, tmp_path / 'second')


def test_duplicate_visit_coalesces_and_conflicting_t1_fails(tmp_path, monkeypatch):
    study = fixture(tmp_path, monkeypatch)
    receipt = study / 'metadata/archive-merge.json'
    record = json.loads(receipt.read_text())
    first = study / 'archive-records/batch-0001'
    second = study / 'archive-records/batch-0002'
    rel_member = Path('999_S_0001/bids/sourcedata/sub-999S0001.json')
    one = json.loads((first / rel_member).read_text())
    two = json.loads((second / rel_member).read_text())
    visit = one['Sessions'][0]
    visit.update(BatchID='first', T1={'ImageID': '800', 'StudyDate': '2020-01-02'})
    visit['Source'] = dict(Step2Root='Step02', SelectionReceipt='/first/selection.json', SelectionSHA256='a' * 64)
    copied = dict(visit, BatchID='second', Source=dict(visit['Source'], Step2Root='Nifti', SelectionReceipt='/second/selection.json'))
    two['Sessions'].append(copied)
    (first / rel_member).write_text(json.dumps(one))
    (second / rel_member).write_text(json.dumps(two))
    for name in ('scan-age.tsv', '01-selection/source-qc/image_qc.tsv'):
        p1, p2 = first / 'cohort_metadata/evidence' / name, second / 'cohort_metadata/evidence' / name
        write(p2, age.read(p2) + age.read(p1))
    qdir = second / 'cohort_metadata/evidence/01-selection/source-qc'
    (qdir / 'artifact.json').unlink()
    finish(qdir, 'source_qc_v1', {}, {})
    for path in (first / rel_member, second / rel_member, second / 'cohort_metadata/evidence/scan-age.tsv',
                 qdir / 'image_qc.tsv', qdir / 'artifact.json'):
        record['files'][str(path.relative_to(study))] = sha(path)
    receipt.write_text(json.dumps(record))
    ages, qc = age.merged_inputs(study, tmp_path / 'ok')
    assert len(age.read(ages)) == 2 and len(age.read(qc / 'image_qc.tsv')) == 2
    two['Sessions'][-1]['T1']['StudyDate'] = '2020-01-03'
    (second / rel_member).write_text(json.dumps(two))
    record['files'][str((second / rel_member).relative_to(study))] = sha(second / rel_member)
    receipt.write_text(json.dumps(record))
    with pytest.raises(ValueError, match='Conflicting batch membership'):
        age.merged_inputs(study, tmp_path / 'conflict')


def portable_fixture(tmp_path, monkeypatch):
    from test_longitudinal_merge import package
    process = import_module('🔴06-archive-merge.code.internal._06_02_merge').process
    from support.workflow._archive_files import encoded
    from support.pipeline._participant_metadata import mapping_files

    first = package(tmp_path / 'batch-a', portable=True)
    second = package(tmp_path / 'batch-b', epi='201', portable=True)
    study = tmp_path / 'portable'
    process([first, second], study, reprocess=True)
    record = study / 'bids/adni_verification.json'
    data = json.loads(record.read_text())
    for row in data['quality']:
        row['SOURCE_QC_STATUS'] = 'pass'
    record.write_bytes(encoded(data))
    description = study / 'bids/dataset_description.json'
    desc = json.loads(description.read_text())
    desc['ADNIVerificationSHA256'] = sha(record)
    description.write_bytes(encoded(desc))
    metadata = study / 'metadata'
    metadata.mkdir()
    (study / '03-imaging').mkdir()
    (study / '03-imaging/merged-review.json').write_text('{}')
    (metadata / 'bids_session_mapping.tsv').write_text('mapping\n')
    paths = [record, *mapping_files(study / 'bids')]
    files = {p.relative_to(study).as_posix(): sha(p) for p in paths}
    receipt = metadata / 'archive-merge.json'
    receipt.write_text(json.dumps(dict(imaging_review='pending_review', files=files)))
    mapping = {(p['bids_subject_id'], p['bids_session_id']): p for p in data['pairs']}
    monkeypatch.setattr(_archive_review, 'merged_mapping', lambda root: mapping)
    return study, record, description, receipt


def rewrite_portable(study, record, description, receipt, change):
    from support.workflow._archive_files import encoded
    data = json.loads(record.read_text())
    change(data)
    record.write_bytes(encoded(data))
    desc = json.loads(description.read_text())
    desc['ADNIVerificationSHA256'] = sha(record)
    description.write_bytes(encoded(desc))
    merged = json.loads(receipt.read_text())
    merged['files'][record.relative_to(study).as_posix()] = sha(record)
    receipt.write_text(json.dumps(merged))


def test_portable_clinical_inputs_and_independent_overrides(tmp_path, monkeypatch):
    study, record, description, receipt = portable_fixture(tmp_path, monkeypatch)
    ages, qc = age.merged_inputs(study, tmp_path / 'out')
    assert {r['IMAGE_ID'] for r in age.read(ages)} == {'200', '201'}
    assert {r['IMAGE_ID'] for r in age.read(qc / 'image_qc.tsv')} == {'200', '201'}
    assert age.merged_inputs(study, tmp_path / 'out') == (ages, qc)
    assert age.merged_inputs(study, tmp_path / 'age-only', need_qc=False)[1] is None
    assert age.merged_inputs(study, tmp_path / 'qc-only', need_age=False)[0] is None
    record.write_bytes(record.read_bytes() + b' ')
    with pytest.raises(ValueError, match='evidence changed'):
        age.merged_inputs(study, tmp_path / 'tampered')


@pytest.mark.parametrize('change, message', [
    (lambda d: d['ages'][0].update(PTID='999_S_0002'), 'identity conflicts'),
    (lambda d: d['quality'][0].update(MRI_STUDY_DATE='2021-01-01'), 'identity conflicts'),
    (lambda d: d['quality'][0].update(MODALITY='T1'), 'Invalid standalone source QC'),
    (lambda d: d['ages'].pop(), 'Missing scan-age evidence'),
    (lambda d: d['quality'].pop(), 'Missing source QC evidence'),
])
def test_portable_rejects_inconsistent_clinical_rows(tmp_path, monkeypatch, change, message):
    study, record, description, receipt = portable_fixture(tmp_path, monkeypatch)
    rewrite_portable(study, record, description, receipt, change)
    with pytest.raises(ValueError, match=message):
        age.merged_inputs(study, tmp_path / 'out')


def test_portable_rejects_tampered_mapping(tmp_path, monkeypatch):
    study, _, _, _ = portable_fixture(tmp_path, monkeypatch)
    path, = (study / 'bids').glob('sub-*/sub-*_mapping.json')
    path.write_text(path.read_text() + ' ')
    with pytest.raises(ValueError, match='evidence changed'):
        age.merged_inputs(study, tmp_path / 'out')


def test_repack_verified_reprocessed_dataset_with_subject_scoped_evidence(tmp_path):
    from zipfile import ZipFile
    from test_longitudinal_merge import package
    from support.pipeline._participant_metadata import verification_record
    process = import_module('🔴06-archive-merge.code.internal._06_02_merge').process
    pack = import_module('🔴06-archive-merge.code.internal._06_01_pack').pack

    first = package(tmp_path / 'source-a', epi='200', portable=True)
    second = package(tmp_path / 'source-b', epi='201', portable=True)
    third = package(tmp_path / 'source-c', subject='999_S_9998', epi='202', t1='101', portable=True)
    study = tmp_path / 'reprocessing study'
    process([first, second, third], study, reprocess=True)
    source = verification_record(study / 'bids')
    # Distinct per-scan timing sources expose accidental cross-participant copying.
    from support.workflow._archive_files import encoded
    source['timing'] = {iid: {'matches': [[f'timing-{iid}.tsv', 1, 'synthetic', {}]]}
                        for iid in source['sources']}
    source['timing_sources'] = {f'timing-{iid}.tsv': iid for iid in source['sources']}
    source['phase']['MRIQC'] = {iid: [{'image_id': iid}] for iid in source['sources']}
    record = study / 'bids/adni_verification.json'
    record.write_bytes(encoded(source))
    desc = study / 'bids/dataset_description.json'
    description = json.loads(desc.read_text())
    description['ADNIVerificationSHA256'] = sha(record)
    desc.write_bytes(encoded(description))
    archives = tmp_path / 'repacked archives'
    pack(study, archives, dataset=study / 'bids')
    subjects = [archives / '999_S_9999.zip', archives / '999_S_9998.zip']
    for path, ids in zip(subjects, ({'200', '201'}, {'202'})):
        with ZipFile(path) as archive:
            evidence = json.loads(archive.read('manifest.json'))['step4a']
        assert evidence['version'] == 2
        assert set(evidence['sources']) == ids
        assert {r['IMAGE_ID'] for r in evidence['ages']} == ids
        assert {r['IMAGE_ID'] for r in evidence['quality']} == ids
        assert {r['PTID'] for r in evidence['images']} == {path.stem}
        assert set(evidence['timing']) == set(evidence['phase']['MRIQC']) == ids
        assert set(evidence['timing_sources']) == {f'timing-{iid}.tsv' for iid in ids}
    again = tmp_path / 'reprocessed again'
    process(subjects, again, reprocess=True)
    result = verification_record(again / 'bids')
    assert result['sources'] == source['sources']
    assert result['ages'] == source['ages']
    assert result['quality'] == source['quality']
    assert result['timing'] == source['timing'] and result['phase'] == source['phase']
    mixed = tmp_path / 'mixed original and repacked'
    process([subjects[0], third], mixed, reprocess=True)
    assert verification_record(mixed / 'bids')['sources'] == source['sources']
    record = study / 'bids/adni_verification.json'
    saved = record.read_bytes()
    record.write_bytes(saved + b' ')
    with pytest.raises(ValueError, match='verification record changed'):
        pack(study, tmp_path / 'tampered', dataset=study / 'bids')
    from support.pipeline._participant_metadata import selection_digest
    source['sources']['200']['batch'] = 'wrong-batch'
    source['selection_sha256'] = selection_digest(source['sources'])
    record.write_bytes(encoded(source))
    description['ADNIVerificationSHA256'] = sha(record)
    desc.write_bytes(encoded(description))
    with pytest.raises(ValueError, match='Archived selection differs'):
        pack(study, tmp_path / 'inconsistent', dataset=study / 'bids')
