"""Append study command errors to a private Excel workbook."""
from datetime import datetime, timezone
import fcntl
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from uuid import uuid4


from ._step_paths import study_folders


WORKBOOK = 'pipeline_errors.xlsx'
HEADERS = ('Time (UTC)', 'Stage', 'Command', 'Status', 'Participant', 'EPI Image ID',
           'T1 Image ID', 'BIDS Session', 'Reason', 'Evidence', 'Run ID')


def failure_folder(destination):
    """Keep the scan workbook beside its stage output, including custom folder names."""
    return destination.with_name(destination.name + '_❌fail')


def new_error_sheet(headers, widths, *, workbook=None, title='Errors'):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    sheet = Workbook().active if workbook is None else workbook.create_sheet()
    sheet.title = title
    sheet.append(headers)
    sheet.freeze_panes = 'A2'
    for index, width in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    return sheet


def append_errors(sheet, rows, message_column):
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    from openpyxl.styles import Alignment

    for index, row in enumerate(rows, sheet.max_row + 1):
        if index > 1_048_576:
            raise ValueError('Excel error report exceeds the row limit.')
        for column, value in enumerate(row, 1):
            cell = sheet.cell(index, column, ILLEGAL_CHARACTERS_RE.sub('', str(value)))
            cell.data_type = 's'
        sheet.cell(index, message_column).alignment = Alignment(wrap_text=True, vertical='top')
    sheet.auto_filter.ref = sheet.dimensions


class StudyErrors:
    def __init__(self, study, stage, action):
        self.path = study_folders(study).metadata / WORKBOOK
        self.stage = stage
        self.action = action
        self.run_id = uuid4().hex
        self.rows = []
        self.lock = Lock()

    def add(self, reason, *, status='Error', subject='', epi='', t1='', session='', evidence='',
            stage=None, action=None):
        when = datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')
        with self.lock:
            self.rows.append((when, stage or self.stage, action or self.action, status, subject,
                              epi, t1, session, reason, evidence, self.run_id))

    def save(self):
        if not self.rows:
            return
        parent = self.path.parent
        parent.mkdir(mode=0o700, exist_ok=True)
        if parent.is_symlink():
            raise ValueError(f'Error workbook directory is a symlink: {parent}')
        lock_path = parent / '.pipeline-errors.lock'
        with os.fdopen(os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), 'r+') as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            self._write()

    def _write(self):
        from openpyxl import load_workbook

        path = self.path
        if path.is_symlink():
            raise ValueError(f'Error workbook is a symlink: {path}')
        if path.exists():
            workbook = load_workbook(path)
            if 'Errors' not in workbook:
                raise ValueError(f'Missing Errors worksheet in {path}')
            sheet = workbook['Errors']
            if tuple(cell.value for cell in sheet[1]) != HEADERS:
                raise ValueError(f'Unexpected error workbook columns in {path}')
        else:
            sheet = new_error_sheet(HEADERS, (24, 22, 16, 12, 17, 17, 17, 24, 76, 62, 36))
            workbook = sheet.parent

        append_errors(sheet, self.rows, 9)
        with NamedTemporaryFile(dir=path.parent, suffix='.xlsx', delete=False) as stream:
            temporary = Path(stream.name)
        try:
            workbook.save(temporary)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
