"""Render live progress and console text without executing logged content."""
from datetime import datetime
from html import escape
from io import BytesIO
from pathlib import Path
import re
import time
from zipfile import ZIP_DEFLATED, ZipFile

import psutil
import streamlit as st

from ._runs import ACTIVE, LOGS, events, read_file, run_folder

LABEL = dict(ready='Ready', starting='Starting', running='Running', stopping='Stopping', finishing='Finishing',
             cancelled='Stopped', succeeded='Complete', failed='Failed', interrupted='Interrupted')


def clock(seconds):
    minutes, seconds = divmod(max(0, int(seconds)), 60)
    hours, minutes = divmod(minutes, 60)
    return f'{hours:02d}:{minutes:02d}:{seconds:02d}'


def memory(state):
    if state['status'] in ACTIVE and 'process_start' in state:
        try:
            process = psutil.Process(state['pid'])
            if process.create_time() == state['process_start']:
                return f'{process.memory_info().rss / 2**20:,.0f} MB'
        except (psutil.Error, KeyError, TypeError, ValueError):
            pass
    return ''


def stage_progress(status, latest):
    kind = latest.get('kind')
    if status == 'succeeded':
        return 100, 'BIDS dataset verified', '100%'
    if status == 'finishing':
        return (100 if kind == 'verified' else 0), 'Finishing the run', ''
    if status in ('cancelled', 'failed', 'interrupted', 'stopping'):
        return 0, {'cancelled': 'Stopped before publication', 'failed': 'Review the execution console',
                   'interrupted': 'Worker disconnected', 'stopping': 'Stop requested'}[status], ''
    if kind in ('check', 'copy'):
        done, total = latest['completed'], latest['total']
        fraction = int(100 * done / max(total, 1))
        detail = 'Checking original scans' if kind == 'check' else 'Copying sessions'
        return fraction, detail, f'{done:,} / {total:,}  ·  {fraction}%'
    if kind == 'publish':
        return 100, 'Publishing BIDS and checking the participant mappings', 'Copy complete'
    if kind == 'verified':
        return 100, 'Finishing the run', 'Copy complete'
    if kind == 'error':
        return 0, 'Recording the error', ''
    if kind == 'cancelled':
        return 0, 'Stopping', ''
    return 0, 'Waiting for a run' if status == 'ready' else 'Identifying EPI and T1w pairs', ''


def monitor(state, latest):
    status = state.get('status', 'ready')
    elapsed = 0
    if state:
        elapsed = state.get('finished', time.time()) - state['started']
        if status == 'interrupted':
            elapsed = latest.get('elapsed_seconds', 0)
    stats = [('Participants', 'participants'), ('Sessions', 'sessions'), ('Original EPI', 'epi'),
             ('Original T1w', 't1'), ('BIDS images', 'images')]
    counts = ''.join(f'<div><span>{label}</span><b>{escape(str(latest.get(key, "—")))}</b></div>'
                     for label, key in stats)
    fraction, detail, units = stage_progress(status, latest)
    elapsed_text = clock(elapsed)
    usage = escape(memory(state)) if state else ''
    st.html(f'''<div class="run-stats">
      <div class="run-top"><span class="state {escape(status)}">{LABEL.get(status, 'Unknown')}</span>
        <span class="runtime">{usage} &ensp; Elapsed <b>{elapsed_text}</b></span></div>
      <div class="counts">{counts}</div>
      <div class="progress-copy"><strong>{detail}</strong><span>{units}</span></div>
      <div class="track"><div style="width:{fraction}%"></div></div>
    </div>''')


def timestamp(value):
    if isinstance(value, str):
        return datetime.fromisoformat(value).astimezone().strftime('%H:%M:%S')
    return datetime.fromtimestamp(value).strftime('%H:%M:%S')


def timeline(state, records):
    """Fold consecutive per-image counters into the current row for each phase."""
    if not state:
        yield '', 'info', 'Ready for Step 03. Choose a study folder and preview the command.'
        return
    yield timestamp(state['started']), 'info', f"Batch  {state['batch'] or Path(state['study']).name}"
    for index, event in enumerate(records):
        kind = event['kind']
        message = event['message']
        if kind in ('check', 'copy'):
            if index + 1 < len(records) and records[index + 1]['kind'] == kind:
                continue
            message += f"  {event['completed']:,} / {event['total']:,}"
        if kind == 'discovery':
            message = f"{event['participants']:,} participants  ·  {event['sessions']:,} sessions"
        if kind != 'verified' or state['status'] != 'succeeded':
            yield timestamp(event['time']), kind, message
    if state['status'] not in ACTIVE:
        kind = {'succeeded': 'success', 'cancelled': 'cancelled'}.get(state['status'], 'error')
        if not records or state['message'] != records[-1]['message']:
            stamp = timestamp(state['finished']) if 'finished' in state else ''
            yield stamp, kind, state['message']
        if state['status'] == 'succeeded':
            yield '', 'info', f"Saved to  {Path(state['study']) / state['output']}"


def line_html(stamp, kind, message):
    icons = {'error': '×', 'warning': '!', 'success': '✓', 'verified': '✓',
             'cancelled': '■', 'start': '›', 'publish': '→'}
    icon = icons.get(kind, '·')
    return (f'<div class="row {escape(kind)}"><time>{escape(stamp)}</time>'
            f'<b>{icon}</b><span>{escape(message)}</span></div>')


def download(folder):
    data = BytesIO()
    with ZipFile(data, 'w', compression=ZIP_DEFLATED) as bundle:
        for name in ('run.json', *LOGS):
            bundle.writestr(name, read_file(folder, name))
    return data.getvalue()


def console(folder, state, records):
    run_id = state.get('id', 'empty')
    if st.session_state.get('console_id') != run_id:
        st.session_state.console_id = run_id
        st.session_state.pop('frozen_log', None)
        st.session_state.log_filter = 'All events'
        st.session_state.search = ''
    paused = 'frozen_log' in st.session_state
    expanded = st.session_state.get('expanded', False)
    if expanded:
        st.html('''<style>
          .st-key-terminal { position:fixed; inset:12px; width:auto; z-index:1000; }
          .st-key-log_body { height:calc(100dvh - 152px) !important; }
          @media(max-width:760px) { .st-key-log_body { height:calc(100dvh - 275px) !important; } }
        </style>''')
    with st.container(key='terminal', gap='small'):
        with st.container(horizontal=True, vertical_alignment='center', gap='xsmall'):
            st.html('<div class="console-title"><b>›_</b> Execution console</div>')
            query = st.text_input('Search logs', key='search', icon=':material/search:', placeholder='Search logs',
                                  label_visibility='collapsed', width=175, disabled=not state)
            mode = st.selectbox('Log filter', ('All events', 'Warnings', 'Errors', 'stdout', 'stderr'),
                                key='log_filter', label_visibility='collapsed', width=134, disabled=not state)
            live = state.get('status') in ACTIVE
            toggle = st.button('', icon=':material/play_arrow:' if paused else ':material/pause:',
                               help='Resume live log' if paused else 'Pause live log', key='pause_log',
                               disabled=not paused and not live)
            if st.button('', icon=':material/fullscreen_exit:' if expanded else ':material/fullscreen:',
                         help='Collapse console' if expanded else 'Expand console', key='expand_log'):
                st.session_state.expanded = not expanded
                st.rerun()
            st.download_button('', data=lambda: download(folder), file_name=f'step03-{run_id}.zip',
                               mime='application/zip', icon=':material/download:', help='Download logs',
                               disabled=not state, key='log_download', on_click='ignore')
        if not paused:
            rows = list(timeline(state, records))
            logs = {name: read_file(folder, name + '.log', limit=256 * 1024).decode('utf-8', 'replace').splitlines()
                    if state else [] for name in ('stdout', 'stderr')}
            if toggle:
                st.session_state.frozen_log = rows, logs
                st.rerun()
        else:
            rows, logs = st.session_state.frozen_log
            if toggle:
                del st.session_state.frozen_log
                st.rerun()
        if mode in logs:
            rows = [('', 'info' if mode == 'stdout' else 'error', line) for line in logs[mode]]
        else:
            rows = list(rows)
            for line in logs['stderr']:
                if re.search(r'\b\w*warning\b', line, re.I):
                    rows.append(('', 'warning', line))
                elif line.startswith(('Stopped:', 'Error', 'Traceback')) and not any(
                        kind == 'error' and msg in line for _, kind, msg in rows):
                    rows.append(('', 'error', line))
        if mode in ('Warnings', 'Errors'):
            kind = 'warning' if mode == 'Warnings' else 'error'
            rows = [row for row in rows if row[1] == kind]
        visible = [line_html(*row) for row in rows if query.casefold() in ' '.join(row).casefold()]
        text = ''.join(visible[-250:]) or line_html('', 'info', 'No matching lines.')
        with st.container(height=580 if expanded else 250, border=False, autoscroll=not paused, key='log_body'):
            st.html(f'<div class="log">{text}</div>')
        label = 'Paused' if paused else ('Live' if live else 'Step 03')
        suffix = f'Run {run_id}' if state else 'No run selected'
        st.html(f'<div class="console-foot"><span>{label}</span><span>{suffix}</span></div>')


def display(study, state):
    folder = run_folder(study, state['id']) if state else None
    records = list(events(folder)) if state else []
    monitor(state, records[-1] if records else {})
    console(folder, state, records)
