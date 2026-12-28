from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

from openpyxl import load_workbook
from openpyxl.workbook.workbook import Workbook
import pytest

from test_study_commands import START, cli, imaging


def test_cli_appends_failures_from_two_stages_to_one_workbook(tmp_path):
    cli('01-selection/code/01_00_select_scans.py', tmp_path, success=False)
    cli('04-preprocessing/code/sessionwise_preprocessing/03_01_imaging.py', tmp_path, 'preprocess', success=False)
    sheet = load_workbook(tmp_path / 'metadata/pipeline_errors.xlsx')['Errors']
    headers, *rows = sheet.values
    errors = [dict(zip(headers, row)) for row in rows]
    assert [(r['Stage'], r['Status']) for r in errors] == [('01-selection', 'Error'), ('04-preprocessing', 'Error')]
    assert 'MRIQC.csv' in errors[0]['Reason']
    assert '07.binding-receipt.json' in errors[1]['Reason']
    assert errors[0]['Run ID'] != errors[1]['Run ID']
    assert sheet.freeze_panes == 'A2' and sheet.auto_filter.ref == 'A1:K3'


def test_concurrent_appends_and_failed_write_preserve_workbook(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(START))
    from support.error_log import StudyErrors

    def record(index):
        errors = StudyErrors(tmp_path, '02-bids', 'bind')
        errors.add(f'=failure {index}')
        errors.save()
        return errors.path

    with ThreadPoolExecutor(max_workers=2) as executor:
        path, _ = executor.map(record, (1, 2))
    sheet = load_workbook(path)['Errors']
    assert {sheet['I2'].value, sheet['I3'].value} == {'=failure 1', '=failure 2'}
    assert sheet['I2'].data_type == sheet['I3'].data_type == 's'
    previous = path.read_bytes()

    def fail_save(workbook, filename):
        filename.write_text('partial write')
        raise OSError('failed during Excel save')

    monkeypatch.setattr(Workbook, 'save', fail_save)
    with pytest.raises(OSError, match='failed during Excel save'):
        record(3)
    assert path.read_bytes() == previous
    assert list(path.parent.glob('*.xlsx')) == [path]


def test_xcpd_failure_and_skip_include_image_ids_and_evidence(tmp_path, imaging):
    from support.error_log import StudyErrors

    errors = StudyErrors(tmp_path, '05-postprocessing', 'postprocess')
    for epi, outcome in [('200', 'failed'), ('201', 'skipped_insufficient_time')]:
        attempt = tmp_path / epi
        attempt.mkdir()
        (attempt / 'output_validation.json').write_text('{"xcpd_errors": ["validation detail"]}')
        app = SimpleNamespace(run_one=lambda row: outcome, latest=lambda row: (attempt, {'status': outcome}))
        row = dict(ptid='999_S_9999', epi_image_id=epi, mt1_image_id='100', ses=f'ses-EPII{epi}T1I100')
        assert imaging.run_xcpd_case(app, row, errors) == outcome
    errors.save()
    sheet = load_workbook(errors.path)['Errors']
    assert [(sheet[f'D{i}'].value, sheet[f'F{i}'].value) for i in (2, 3)] == [
        ('Error', '200'), ('Skipped', '201')]
    assert 'validation detail' in sheet['I2'].value and sheet['J2'].value.endswith('200/output_validation.json')
