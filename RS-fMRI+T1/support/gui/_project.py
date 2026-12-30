"""Translate the local form into the same arguments as the documented Step 3 command."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import shlex
import sys
from tempfile import NamedTemporaryFile
from types import SimpleNamespace

from support.start._step_paths import check_conversion_output
from support.start._study import LAB, STEP3_DIR, locate_study

SCRIPT = LAB / '🔴03-bids/code/02_00_prepare_bids.py'
SETTINGS = Path.home() / '.config/adni-pipeline/step3.json'


def study_path(value):
    """Use the same study boundaries as the CLI, before creating a log directory."""
    if not value.strip() or not Path(value).expanduser().is_absolute():
        raise ValueError('Enter the full path of the study folder containing Step02.')
    folder = Path(value).expanduser()
    if folder.is_symlink():
        raise ValueError('Choose the study folder directly, without a symbolic link.')
    root = locate_study(SimpleNamespace(study=value, action='convert', nifti_dir=None))
    if root != folder.resolve():
        raise ValueError(f'Use the study folder here: {root}')
    if (root / 'metadata').is_symlink() or (root / 'metadata/runs').is_symlink():
        raise ValueError('Choose a study with local metadata and run folders.')
    return root


@dataclass(frozen=True)
class Project:
    study: Path
    output: str = STEP3_DIR
    batch: str = ''

    @classmethod
    def parse(cls, study, output, batch):
        root = study_path(study)
        for label, field in (('Output folder', output), ('Batch ID', batch or root.name)):
            if (not field.strip() or field in ('.', '..') or '/' in field or '\\' in field
                    or any(ord(c) < 32 for c in field)):
                raise ValueError(f'{label} must be a single name.')
        if output.startswith('.'):
            raise ValueError('Use a visible output folder in the study.')
        check_conversion_output(root, 'Step03', root / output)
        return cls(root, output, batch)

    @property
    def destination(self):
        return self.study / self.output

    def command(self):
        argv = [sys.executable, str(SCRIPT), str(self.study), '--bids', str(self.destination)]
        if self.batch:
            argv.append(f'--batch-id={self.batch}')
        return argv

    def preview(self):
        return shlex.join(self.command())

    def fields(self):
        return dict(study=str(self.study), output=self.output, batch=self.batch)


def write_json(path, payload):
    """Readers see only a complete private settings file or run record."""
    stream = NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            json.dump(payload, stream, indent=2, ensure_ascii=False)
            stream.write('\n')
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def load_settings():
    values = dict(study='', output=STEP3_DIR, batch='')
    if SETTINGS.is_symlink() or SETTINGS.parent.is_symlink():
        raise ValueError('The saved settings path is a symbolic link.')
    if SETTINGS.exists():
        data = json.loads(SETTINGS.read_text(encoding='utf-8'))
        if not isinstance(data, dict) or any(not isinstance(data.get(k), str) for k in values):
            raise ValueError('Saved settings could not be read. Save the current form to replace them.')
        values.update({key: data[key] for key in values})
    return values


def initial_settings():
    if os.environ.get('ADNI_WORK_DIR'):
        return dict(study=os.environ['ADNI_WORK_DIR'], output=os.getenv('STEP_NAME', STEP3_DIR), batch='')
    return load_settings()


def save_settings(project):
    if SETTINGS.parent.is_symlink() or SETTINGS.is_symlink():
        raise ValueError('The saved settings path is a symbolic link.')
    SETTINGS.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    write_json(SETTINGS, project.fields())
