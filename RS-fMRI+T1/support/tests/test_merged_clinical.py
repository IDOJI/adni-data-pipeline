import csv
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
