"""Exercise the optional local UI with the real Step 3 command and synthetic files."""
from io import BytesIO
import html
import json
from pathlib import Path
import shlex
import subprocess
from zipfile import ZipFile

import pytest

from support.gui import _project, _runs
from support.tests.test_step3_manager import make_study, wait_run

GUI = Path(__file__).resolve().parents[1] / 'gui'


def test_launcher_is_local_and_executable():
    script = GUI / '00_31_pipeline_manager.command'
    subprocess.run(['bash', '-n', script], check=True)
    assert script.stat().st_mode & 0o111
    assert '--server.address=127.0.0.1' in script.read_text()
    assert '--browser.gatherUsageStats=false' in script.read_text()


@pytest.fixture
def app(tmp_path, monkeypatch):
    ui = pytest.importorskip('streamlit.testing.v1')
    monkeypatch.setattr(_project, 'SETTINGS', tmp_path / 'preferences' / 'step3.json')
    monkeypatch.delenv('ADNI_WORK_DIR', raising=False)
    monkeypatch.delenv('STEP_NAME', raising=False)
    monkeypatch.delenv('PREVIOUS_STEP', raising=False)
    return ui.AppTest.from_file(str(GUI / '00_31_pipeline_manager.py'), default_timeout=15).run()


def console(app):
    assert not app.exception
    return next(html.proto.body for html in app.get('html') if 'class="log"' in html.proto.body)


def test_preview_and_saved_form_do_not_start_a_job(app, tmp_path):
    assert app.button(key='run').disabled
    study, _ = make_study(tmp_path)
    (study / 'Step02').rename(study / 'Step2')
    app.text_input(key='study').set_value(str(study)).run()
    app.text_input(key='previous_step').set_value('Step2').run()
    app.text_input(key='output').set_value('BIDS prepared').run()
    app.button(key='save').click().run()
    app.text_input(key='output').set_value('../outside').run()
    assert app.button(key='run').disabled and app.error
    app.button(key='load').click().run()
    assert app.text_input(key='previous_step').value == 'Step2'
    assert app.text_input(key='output').value == 'BIDS prepared'
    app.button(key='preview').click().run()
    assert not app.exception
    assert shlex.split(app.code[0].value) == _project.Project(study, 'BIDS prepared', previous_step='Step2').command()
    assert not (study / 'metadata').exists()
    assert not (study / 'BIDS prepared').exists()


def test_run_open_history_filter_and_download(app, tmp_path):
    from support.gui._console_view import download

    study, _ = make_study(tmp_path)
    (study / 'Step02').rename(study / 'Previous scans')
    app.text_input(key='study').set_value(str(study)).run()
    app.text_input(key='previous_step').set_value('Previous scans').run()
    runs = []
    for output in ('Step03', 'BIDS second'):
        app.text_input(key='output').set_value(output).run()
        app.button(key='run').click().run()
        run_id = _runs.history(study)[0]['id']
        assert wait_run(study, run_id)['status'] == 'succeeded'
        mapping = json.loads((study / output / 'sub-999S9999/sub-999S9999_mapping.json').read_text())
        assert mapping['Sessions'][0]['Source']['Step2Root'] == str(study / 'Previous scans')
        assert not (study / output / 'sourcedata').exists()
        app.run()
        assert app.selectbox(key='history_id').value == run_id
        assert f'{output}</span>' in console(app)
        assert f'Batch  {html.escape(study.name)}' in console(app)
        runs.append(run_id)
    assert len(set(runs)) == 2
    app.selectbox(key='history_id').select(runs[0]).run()
    assert 'BIDS second' not in console(app)
    app.text_input(key='search').set_value('publish').run()
    assert 'Publish BIDS' in console(app) and 'Copy BIDS' not in console(app)
    app.text_input(key='search').set_value('').run()
    app.selectbox(key='log_filter').select('stdout').run()
    assert 'Copied 3 acquisitions' in console(app)
    folder = _runs.run_folder(study, runs[0])
    with ZipFile(BytesIO(download(folder))) as bundle:
        assert set(bundle.namelist()) == {'run.json', *_runs.LOGS}
        assert json.loads(bundle.read('run.json'))['id'] == runs[0]
        assert bundle.read('events.jsonl') == (folder / 'events.jsonl').read_bytes()


def test_error_view_handles_a_partial_event(app, tmp_path):
    study, _ = make_study(tmp_path, broken=True)
    run_id = _runs.start(_project.Project(study))
    assert wait_run(study, run_id)['status'] == 'failed'
    folder = _runs.run_folder(study, run_id)
    with (folder / 'events.jsonl').open('a') as stream:
        stream.write('{"kind":')
    app.text_input(key='study').set_value(str(study)).run()
    app.selectbox(key='log_filter').select('Errors').run()
    assert 'No matching lines' not in console(app)
    app.selectbox(key='log_filter').select('stderr').run()
    assert 'Stopped:' in console(app)


def test_publishing_and_failure_are_distinct_from_success():
    pytest.importorskip('streamlit')
    from support.gui._console_view import stage_progress

    assert stage_progress('running', dict(kind='copy', completed=3, total=4))[0] == 75
    assert stage_progress('running', dict(kind='publish'))[0] == 100
    assert stage_progress('running', dict(kind='verified'))[1] == 'Finishing the run'
    assert 'error' in stage_progress('running', dict(kind='error'))[1]
    assert stage_progress('failed', dict(kind='verified'))[0] == 0
