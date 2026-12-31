"""Exercise the Step 3 command with private descriptors and synthetic scans."""
from datetime import datetime, timedelta
from importlib import import_module
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from openpyxl import load_workbook
import pytest

from support.start._events import ExecutionEvents
from support.start._study import study_bids


CLI = Path(__file__).resolve().parents[2] / '🔴03-bids/code/02_00_prepare_bids.py'
RUN_ID = '0123456789abcdef' * 2


@pytest.fixture
def study(tmp_path):
    root = tmp_path / 'Study [A]'
    for kind, image in [('EPI', 101), ('EPI', 102), ('T1', 201)]:
        stem = root / 'Step02_dicom-to-nifti' / '999_S_0001' / kind / f'999_S_0001_{kind}_2020-01-01_I{image}'
        stem.parent.mkdir(parents=True, exist_ok=True)
        stem.with_suffix('.nii.gz').write_bytes(b'fake image')
        stem.with_suffix('.json').write_text('{}')
    return root


@pytest.fixture
def stream(tmp_path, monkeypatch):
    path = tmp_path / 'events.jsonl'
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_APPEND, 0o600)
    monkeypatch.setenv('ADNI_STEP3_EVENTS_FD', str(fd))
    monkeypatch.setenv('ADNI_STEP3_RUN_ID', RUN_ID)
    try:
        yield fd, path
    finally:
        os.close(fd)


@pytest.fixture
def cancel_pipe(monkeypatch):
    reader, writer = os.pipe()
    os.set_blocking(reader, False)
    monkeypatch.setenv('ADNI_STEP3_CANCEL_FD', str(reader))
    try:
        yield reader, writer
    finally:
        os.close(reader)
        os.close(writer)


def records(stream):
    lines = stream[1].read_text().splitlines(keepends=True)
    assert lines and all(line.endswith('\n') for line in lines)
    events = [json.loads(line) for line in lines]
    for event in events:
        assert datetime.fromisoformat(event['time']).utcoffset() == timedelta()
        assert event['run_id'] == RUN_ID
        assert event['message']
        assert type(event['elapsed_seconds']) is int
    return events


def test_private_stream_preserves_cli_and_counts_reused_t1(study, stream, cancel_pipe):
    result = subprocess.run([sys.executable, '-B', CLI, study],
                            pass_fds=(stream[0], cancel_pipe[0]), capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr
    target = study / 'Step03_BIDS'
    assert result.stdout == f'Copied 3 acquisitions into {target}. See {target}/sub-<id>/sub-<id>_mapping.json\n'
    events = records(stream)
    assert [e['kind'] for e in events] == [
        'start', 'discovery', 'check', 'check', 'check', 'copy', 'copy', 'publish', 'verified']
    assert events[0]['batch_id'] == study.name
    assert events[0]['original'] == str(study / 'Step02_dicom-to-nifti')
    assert events[0]['destination'] == str(target)
    assert [e['completed'] for e in events if e['kind'] == 'check'] == [1, 2, 3]
    assert [e['images'] for e in events if e['kind'] == 'copy'] == [2, 4]
    counts = dict(participants=1, sessions=2, epi=2, t1=1, images=4, completed=2, total=2)
    assert {key: events[-1][key] for key in counts} == counts
    assert all(type(events[-1][key]) is int for key in counts)
    assert len(list(target.rglob('*.nii.gz'))) == 4
    assert study_bids(study) == target
    assert not (study / 'metadata/current.json').exists()


@pytest.mark.parametrize('value', ['A' * 32, 'a' * 31, '../events.jsonl'])
def test_reject_invalid_manager_run_id(stream, monkeypatch, value):
    monkeypatch.setenv('ADNI_STEP3_RUN_ID', value)
    with pytest.raises(ValueError, match='ADNI_STEP3_RUN_ID'):
        ExecutionEvents.from_environment()
    assert not stream[1].read_bytes()


def test_legacy_discovery_does_not_read_manager_environment(study, stream):
    source = import_module('🔴03-bids.code.internal._02_25_original_to_bids')
    assert len(source.discover_rows(study / 'Step02_dicom-to-nifti')) == 3
    assert not stream[1].read_bytes()


@pytest.mark.parametrize('with_fd', [True, False])
def test_failure_and_excel_share_run_id(study, stream, monkeypatch, with_fd):
    if not with_fd:
        monkeypatch.delenv('ADNI_STEP3_EVENTS_FD')
    next((study / 'Step02_dicom-to-nifti').rglob('*.json')).write_text('[]')
    result = subprocess.run([sys.executable, '-B', CLI, study], pass_fds=(stream[0],),
                            capture_output=True, text=True, timeout=15)
    assert result.returncode == 1 and 'Expected a JSON object' in result.stderr
    assert not (study / 'Step03_BIDS').exists()
    workbook = load_workbook(study / 'Step03_BIDS_❌fail/pipeline_errors.xlsx')
    run_id = workbook['Errors']['K2'].value
    if with_fd:
        assert records(stream)[-1]['kind'] == 'error'
        assert run_id == RUN_ID
    else:
        assert run_id != RUN_ID and not stream[1].read_bytes()


@pytest.mark.parametrize('request_stop', [b'1', b''])
def test_cancel_before_staging(study, stream, monkeypatch, request_stop):
    reader, writer = os.pipe()
    try:
        os.set_blocking(reader, False)
        monkeypatch.setenv('ADNI_STEP3_CANCEL_FD', str(reader))
        os.write(writer, request_stop)
        os.close(writer)
        result = subprocess.run([sys.executable, '-B', CLI, study], pass_fds=(stream[0], reader),
                                capture_output=True, text=True, timeout=15)
    finally:
        os.close(reader)
    assert result.returncode == 130
    assert records(stream)[-1]['kind'] == 'cancelled'
    assert not (study / 'shared-metadata').exists()
    assert not (study / 'Step03_BIDS').exists()


@pytest.mark.parametrize('phase', ['check', 'copy', 'last-copy', 'publish'])
def test_cancel_boundary(study, stream, cancel_pipe, monkeypatch, phase):
    cli = import_module('🔴03-bids.code.02_00_prepare_bids')
    monkeypatch.setattr(sys, 'argv', [str(CLI), str(study)])
    emit = cli.ExecutionEvents.emit

    def stop(events, kind, message, **fields):
        emit(events, kind, message, **fields)
        if kind == phase or (phase == 'last-copy' and kind == 'copy' and fields['completed'] == fields['total']):
            os.write(cancel_pipe[1], b'1')

    monkeypatch.setattr(cli.ExecutionEvents, 'emit', stop)
    if phase != 'publish':
        with pytest.raises(SystemExit) as exc:
            cli.main()
        assert exc.value.code == 130
        assert records(stream)[-1]['kind'] == 'cancelled'
        assert 'publish' not in [e['kind'] for e in records(stream)]
        assert study_bids(study) is None
        assert not (study / 'Step03_BIDS').exists()
        assert not (study / 'Step03_BIDS_❌fail/pipeline_errors.xlsx').exists()
    else:
        cli.main()
        assert records(stream)[-1]['kind'] == 'verified'
        assert study_bids(study) == study / 'Step03_BIDS'
    assert not list(study.glob('.adni-bids-*'))


@pytest.mark.parametrize('tty', [False, True])
@pytest.mark.parametrize('published', [False, True])
def test_reject_unverified_participant_mapping(study, stream, monkeypatch, capsys, tty, published):
    cli = import_module('🔴03-bids.code.02_00_prepare_bids')
    monkeypatch.setattr(sys, 'argv', [str(CLI), str(study)])
    if tty:
        pytest.importorskip('rich')
        monkeypatch.setattr(sys.stdout, 'isatty', lambda: True)
        monkeypatch.setenv('TERM', 'xterm-256color')
    reader = cli.source.read_participant

    def damaged(path):
        return {} if path.is_relative_to(study / 'Step03_BIDS') == published else reader(path)

    monkeypatch.setattr(cli.source, 'read_participant', damaged)
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 1
    kinds = [e['kind'] for e in records(stream)]
    assert kinds[-2:] == ['publish' if published else 'copy', 'error']
    assert ('publish' in kinds) == published
    assert study_bids(study) is None
    assert not (study / 'Step03_BIDS').exists()
    if tty:
        output = capsys.readouterr()
        assert '2/2 sessions (100%)' in output.out
        assert 'Failed' in output.out and re.search(r'Errors +1\b', output.out)
        assert 'Success' not in output.out and 'Saved to' not in output.out
        message = 'Published dataset does not match' if published else 'Staged participant mapping differs'
        assert message in output.err


@pytest.mark.parametrize('rich_available', [True, False])
def test_tty_with_optional_rich(study, monkeypatch, capsys, rich_available):
    cli = import_module('🔴03-bids.code.02_00_prepare_bids')
    monkeypatch.setattr(sys, 'argv', [str(CLI), str(study)])
    monkeypatch.setattr(sys.stdout, 'isatty', lambda: True)
    monkeypatch.setenv('TERM', 'xterm-256color')
    if not rich_available:
        monkeypatch.setitem(sys.modules, 'rich.console', None)
    else:
        pytest.importorskip('rich')
    cli.main()
    output = capsys.readouterr().out
    if rich_available:
        assert 'ADNI Pipeline | Step 03' in output and 'BIDS Dataset Preparation' in output
        assert 'Study [A]' in output and str(study / 'Step02_dicom-to-nifti') in output
        assert re.search(r'Participants +1\b', output)
        assert re.search(r'Sessions +2\b', output)
        assert re.search(r'Acquisitions +3\b', output)
        assert 'EPI 2' in output and 'T1w 1' in output and 'BIDS NIfTI 4' in output
        assert output.index('2/2 sessions (100%)') < output.index('Dataset published')
        assert output.index('Dataset published') < output.index('Participant mappings verified') < output.index('Success')
        assert re.search(r'Warnings +0\b', output) and re.search(r'Errors +0\b', output)
        assert re.search(r'Elapsed +\d+:\d{2}:\d{2}', output)
        assert 'Saved to' in output and str(study / 'Step03_BIDS') in output
        assert 'Copied 3 acquisitions' not in output
    else:
        assert output.startswith('Copied 3 acquisitions')


def test_doctor_creates_stage_local_input_directories(tmp_path, monkeypatch):
    from importlib.util import module_from_spec, spec_from_file_location
    from pathlib import Path
    from unittest.mock import patch

    source = Path(__file__).resolve().parents[1] / 'workflow/00_03_inspect_pipeline.py'
    spec = spec_from_file_location('test_installation_doctor', source)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    study = tmp_path / 'new study'
    monkeypatch.setattr(module, 'doctor', lambda: {'repository_commit': 'a' * 40})
    with patch.object(sys, 'argv', ['doctor', 'doctor', '--study', str(study)]):
        module.main()
    assert (study / 'Step00_installation' / ('doctor-' + 'a' * 40 + '.json')).is_file()
    assert (study / 'Step01_selection/1.clinical-data').is_dir()
    assert (study / 'Step01_selection/3.downloaded-dcm').is_dir()
    assert not any((study / name).exists() for name in ('shared-metadata', 'shared-clindata', 'shared-review'))
