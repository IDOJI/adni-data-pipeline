"""Synthetic participant-scoped clinical archiving and tamper checks."""
import copy
import csv
from types import SimpleNamespace

import pytest

from support.pipeline._shared import sha
from support.workflow._archive_clinical import ClinicalInputs, add_clinical, verified_clinical


def write(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def data(ptid, iid):
    return dict(subject=ptid, pairs=[dict(subject_id=ptid, epi_image_id='I' + iid, epi_date='2020-01-01')])


def setup_study(tmp_path):
    study = tmp_path / 'study'
    tables = study / 'shared-clindata'
    review = study / 'shared-review'
    dxfields = ['PTID', 'RID', 'DIAGNOSIS', 'EXAMDATE', 'PHASE']
    ptfields = ['PTID', 'RID', 'VISDATE']
    subjects = ['999_S_0001', '999_S_0002', '999_S_0003']
    write(tables / 'DXSUM.csv', dxfields, [dict(PTID=p, RID=str(i), DIAGNOSIS='1', EXAMDATE='2020-01-01', PHASE='ADNI3')
                                          for i, p in enumerate(subjects, 1)])
    write(tables / 'PTDEMOG.csv', ptfields, [dict(PTID=p, RID=str(i), VISDATE='2020-01-01')
                                            for i, p in enumerate(subjects, 1)])
    write(tables / 'DM.csv', ['SUBJID', 'SEX'], [dict(SUBJID=str(i), SEX='F') for i in range(1, 4)])
    fields = ['IMAGE_ID', 'PTID', 'MRI_STUDY_DATE', 'ST_STATUS', 'EVIDENCE_REF']
    write(review / 'confirmed-st-absence.csv', fields,
          [dict(IMAGE_ID='101', PTID=subjects[0], MRI_STUDY_DATE='2020-01-01', ST_STATUS='confirmed_absent', EVIDENCE_REF='a'),
           dict(IMAGE_ID='103', PTID=subjects[2], MRI_STUDY_DATE='2020-01-01', ST_STATUS='confirmed_absent', EVIDENCE_REF='b')])
    people = {subjects[0]: SimpleNamespace(meta=data(subjects[0], '101')),
              subjects[1]: SimpleNamespace(meta=data(subjects[1], '102'))}
    return study, people


def test_independent_rows_headers_merge_and_tamper(tmp_path):
    study, people = setup_study(tmp_path)
    add_clinical(study, people)
    one, two = [v.meta for v in people.values()]
    assert len(one['clinical']['tables']['DXSUM.csv']['rows']) == 1
    assert one['clinical']['tables']['DM.csv']['rows'] == [{'SUBJID': '1', 'SEX': 'F'}]
    assert len(one['clinical']['tables']['confirmed-st-absence.csv']['rows']) == 1
    assert two['clinical']['tables']['confirmed-st-absence.csv']['rows'] == []
    assert '999_S_0003' not in str(one['clinical']) and '999_S_0003' not in str(two['clinical'])
    merged = ClinicalInputs()
    merged.register(one)
    merged.register(two)
    out = tmp_path / 'output'
    files = merged.publish(out)
    assert verified_clinical(out, {'files': files}) == out / 'archived-clinical'
    assert len(files) == 4
    with (out / 'archived-clinical/DXSUM.csv').open() as f:
        assert len(list(csv.DictReader(f))) == 2
    (out / 'archived-clinical/DXSUM.csv').write_text('changed')
    with pytest.raises(ValueError, match='evidence changed'):
        verified_clinical(out, {'files': files})
    assert verified_clinical(out, {'files': {}}) is None
    with pytest.raises(ValueError, match='Incomplete'):
        verified_clinical(out, {'files': {'archived-clinical/DXSUM.csv': sha(out / 'archived-clinical/DXSUM.csv')}})


def test_missing_profiles_are_not_published(tmp_path):
    study, people = setup_study(tmp_path)
    add_clinical(study, people)
    first, second = [v.meta for v in people.values()]
    del second['clinical']
    archive = ClinicalInputs()
    archive.register(first)
    archive.register(second)
    assert archive.publish(tmp_path / 'out') == {}
    assert not (tmp_path / 'out').exists()


def test_subject_rows_conflict_and_profile_tamper(tmp_path):
    study, people = setup_study(tmp_path)
    add_clinical(study, people)
    first = next(iter(people.values())).meta
    edited = copy.deepcopy(first)
    edited['clinical']['tables']['DXSUM.csv']['rows'][0]['DIAGNOSIS'] = '2'
    with pytest.raises(ValueError, match='table changed'):
        ClinicalInputs().register(edited)
    other = copy.deepcopy(first)
    other['clinical']['tables']['DXSUM.csv']['rows'] = []
    from support.workflow._archive_clinical import encode
    from hashlib import sha256
    item = other['clinical']['tables']['DXSUM.csv']
    item['sha256'] = sha256(encode(item['fields'], item['rows'])).hexdigest()
    archive = ClinicalInputs()
    archive.register(first)
    with pytest.raises(ValueError, match='Conflicting participant clinical rows'):
        archive.register(other)


def test_repeated_subject_unions_only_visit_st_evidence(tmp_path):
    study, people = setup_study(tmp_path)
    first = next(iter(people.values()))
    second_data = data(first.meta['subject'], '104')
    review = study / 'shared-review/confirmed-st-absence.csv'
    with review.open() as f:
        rows = list(csv.DictReader(f))
        fields = list(rows[0])
    rows.append(dict(rows[0], IMAGE_ID='104', EVIDENCE_REF='c'))
    write(review, fields, rows)
    add_clinical(study, {first.meta['subject']: first})
    second = SimpleNamespace(meta=second_data)
    add_clinical(study, {second.meta['subject']: second})
    archive = ClinicalInputs()
    archive.register(first.meta)
    archive.register(second.meta)
    out = tmp_path / 'out'
    archive.publish(out)
    with (out / 'archived-clinical/confirmed-st-absence.csv').open() as f:
        assert {r['IMAGE_ID'] for r in csv.DictReader(f)} == {'101', '104'}


def test_ambiguous_or_conflicting_identity_rejected(tmp_path):
    study, people = setup_study(tmp_path)
    table = study / 'shared-clindata/DXSUM.csv'
    with table.open() as f:
        rows = list(csv.DictReader(f))
        fields = list(rows[0])
    rows[0]['RID'] = '2'
    write(table, fields, rows)
    with pytest.raises(ValueError, match='identity conflict'):
        add_clinical(study, people)
    rows[0]['RID'] = '1'
    rows.append(dict(rows[0], PTID='998_S_0001'))
    write(table, fields, rows)
    with pytest.raises(ValueError, match='Ambiguous clinical RID'):
        add_clinical(study, people)


def test_empty_st_ledger_retains_header_and_duplicate_optional_mismatch_fails(tmp_path):
    study, people = setup_study(tmp_path)
    path = study / 'shared-review/confirmed-st-absence.csv'
    fields = ['IMAGE_ID', 'PTID', 'MRI_STUDY_DATE', 'ST_STATUS', 'EVIDENCE_REF']
    write(path, fields, [])
    add_clinical(study, people)
    first = next(iter(people.values())).meta
    archive = ClinicalInputs()
    archive.register(first)
    missing_optional = copy.deepcopy(first)
    del missing_optional['clinical']['tables']['DM.csv']
    with pytest.raises(ValueError, match='inventory differs'):
        archive.register(missing_optional)
    clean = ClinicalInputs()
    for bundle in people.values():
        clean.register(bundle.meta)
    out = tmp_path / 'out'
    clean.publish(out)
    with (out / 'archived-clinical/confirmed-st-absence.csv').open() as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == fields and list(reader) == []
