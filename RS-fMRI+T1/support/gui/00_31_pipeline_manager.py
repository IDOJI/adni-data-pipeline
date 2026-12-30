"""Local Streamlit viewer and controller for Step 3."""
from datetime import datetime
from html import escape
from pathlib import Path
import sys

import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from support.gui import _project, _runs
from support.gui._console_view import LABEL, display

st.set_page_config(page_title='ADNI Pipeline Manager', page_icon=':material/neurology:', layout='wide')
st.html(Path(__file__).with_name('_style.css'))
session = st.session_state


def banner():
    st.html('''<div class="brand">
       <div class="mark" aria-hidden="true"></div>
       <div><strong>ADNI</strong> Pipeline Manager</div><span class="modality">RS-fMRI + T1w</span>
       <span class="local">Local only</span></div>''')


def load():
    try:
        session.update(_project.load_settings())
        session.pop('history_id', None)
        session.notice = 'Saved settings loaded.'
    except (OSError, ValueError) as exc:
        session.problem = str(exc)


@st.dialog('Choose a study folder')
def browse():
    folder = session.browser_path
    st.text(str(folder))
    try:
        children = sorted(p.name for p in folder.iterdir()
                          if not p.name.startswith('.') and not p.is_symlink() and p.is_dir())
    except OSError as exc:
        st.error(str(exc))
        children = []
    sub = st.selectbox('Subfolders', children, index=None, placeholder='Open a subfolder')
    with st.container(horizontal=True):
        if st.button('Up', icon=':material/arrow_upward:', disabled=folder == folder.parent):
            session.browser_path = folder.parent
            st.rerun(scope='fragment')
        if st.button('Open', disabled=not sub):
            session.browser_path = folder / sub
            st.rerun(scope='fragment')
        if st.button('Use this folder', type='primary'):
            session.chosen = str(folder)
            st.rerun()


@st.dialog('Command preview', width='large')
def preview(project):
    st.code(project.preview(), language='bash', wrap_lines=True)
    st.caption('This command runs in the repository’s Python environment and preserves the Step 2 files.')


def run_label(row):
    when = datetime.fromtimestamp(row['started']).strftime('%b %d, %H:%M:%S')
    action = 'Active' if row['status'] in _runs.ACTIVE else LABEL[row['status']]
    return f"{when}  ·  {row['output']}  ·  {action}"


def change_study():
    session.pop('history_id', None)
    try:
        root = _project.study_path(session.study)
    except (OSError, ValueError, RuntimeError) as exc:
        session.problem = str(exc)
        return
    problems = []
    if not session.previous_step or session.previous_step in _project.STEP2_DIRS:
        try:
            session.previous_step = _project.previous_folder(root)
        except (OSError, ValueError, RuntimeError) as exc:
            session.previous_step = ''
            problems.append(str(exc))
    if not session.output or session.output in (_project.STEP3_DIR, 'Step03'):
        try:
            session.output = _project.default_folder(root, 'Step03').name
        except (OSError, ValueError, RuntimeError) as exc:
            session.output = ''
            problems.append(str(exc))
    session.problem = ' '.join(problems)


def controls():
    """Keep edits and command previews separate from a running or historical invocation."""
    with st.container(key='setup', gap='small'):
        with st.container(horizontal=True, vertical_alignment='center', gap='xsmall'):
            st.html('<div class="panel-title">Project settings</div>')
            st.button('', help='Load saved settings', icon=':material/restore:', key='load',
                      disabled=not _project.SETTINGS.exists(), on_click=load)
            save = st.button('Save', icon=':material/bookmark_border:', key='save')
        st.html('<div class="field-heading">Study folder</div>')
        with st.container(horizontal=True, gap='xsmall'):
            value = st.text_input('Study folder', key='study', label_visibility='collapsed', on_change=change_study,
                                  placeholder='/path/to/adni-work')
            if st.button('', icon=':material/folder_open:', help='Browse folders', key='browse'):
                try:
                    here = Path(value).expanduser() if value else Path.home()
                    session.browser_path = here if here.is_absolute() and here.is_dir() else Path.home()
                    browse()
                except OSError as exc:
                    st.error(str(exc))
        previous_step = st.text_input('Previous step', key='previous_step', placeholder=_project.STEP2_DIR,
                                      help='Folder containing the Step 2 results inside the study folder.')
        output = st.text_input('Output folder', key='output', placeholder=_project.STEP3_DIR)
        project = study = None
        problem = ''
        if value.strip():
            try:
                study = _project.study_path(value)
                project = _project.Project.parse(value, output, '', previous_step)
            except (OSError, ValueError, RuntimeError) as exc:
                problem = str(exc)
        if save:
            if project:
                try:
                    _project.save_settings(project)
                    st.toast('Project settings saved.')
                except (ValueError, OSError) as exc:
                    problem = str(exc)
            else:
                problem = problem or 'Choose a study folder first.'
        if session.get('notice'):
            st.toast(session.pop('notice'))
        problem = session.pop('problem', '') or problem
        if problem:
            st.error(problem)
        try:
            rows = _runs.history(study) if study else []
        except (OSError, ValueError) as exc:
            st.error(f'Cannot read this study’s run history. {exc}')
            rows = []
        current = next((r for r in rows if r['status'] in _runs.ACTIVE), None)
        with st.container(horizontal=True, gap='small', key='actions'):
            if st.button('Preview', key='preview', icon=':material/terminal:', disabled=not project, width='stretch'):
                preview(project)
            if current:
                if st.button('Stop', type='primary', icon=':material/stop:', key='stop', width='stretch',
                             disabled=current['status'] in ('stopping', 'finishing')):
                    try:
                        _runs.stop(study, current['id'])
                    except (ValueError, OSError) as exc:
                        st.error(str(exc))
                    else:
                        st.rerun()
            elif st.button('Run Step 3', type='primary', icon=':material/play_arrow:',
                           disabled=not project, key='run', width='stretch'):
                try:
                    session.new_run = _runs.start(project)
                except (ValueError, OSError) as exc:
                    st.error(str(exc))
                else:
                    st.rerun()
        st.html('<div class="divider"></div>')
        labels = {r['id']: run_label(r) for r in rows}
        focus = session.pop('new_run', None)
        if current or focus or session.get('history_id') not in labels:
            session.history_id = current['id'] if current else focus or next(iter(labels), None)
        st.selectbox('Run history', list(labels), key='history_id',
                     format_func=labels.get, placeholder='No runs in this study',
                     disabled=bool(current) or not rows)
        st.caption('Repository')
        st.html(f'<div class="repo">{escape(str(ROOT.parent))}</div>')
    return study, current or next((r for r in rows if r['id'] == session.history_id), None)


def main():
    if 'study' not in session:
        try:
            session.update(_project.initial_settings())
        except (OSError, ValueError) as exc:
            session.update(study='', output=_project.STEP3_DIR, batch='', previous_step=_project.STEP2_DIR,
                           problem=str(exc))
    if 'chosen' in session:
        session.study = session.pop('chosen')
        change_study()
    banner()
    st.html('<div class="heading"><span>STEP 03</span><h1>Build BIDS</h1></div>')
    left, right = st.columns([1, 2.35], gap='medium')
    with left:
        study, selected = controls()
    with right:
        live = selected and selected['status'] in _runs.ACTIVE

        @st.fragment(run_every=1 if live else None)
        def run_view():
            try:
                state = _runs.read_run(study, selected['id']) if selected else {}
                if live and state['status'] not in _runs.ACTIVE:
                    st.rerun()
                display(study, state)
            except (OSError, ValueError) as exc:
                st.error(f'Cannot open this run. {exc}')

        run_view()


main()
