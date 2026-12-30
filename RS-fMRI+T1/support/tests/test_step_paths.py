"""Verify stage folder selection without running the imaging tools."""
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
from types import SimpleNamespace

import pytest

from support.start._step_paths import (
    STEP_DEFAULTS, check_conversion_output, derivative_root, imaging_path, merged_study, processing_path,
    processing_study, public_output, register_step, reserve_step, step_path,
)
from support.start._study import LAB, processing_folder, step_folder


def test_numbered_stage_folders_and_retry(tmp_path):
    for name in ('Step00', 'Step01', 'Step04A', 'Step04B', 'Step05', 'Step07', 'Step08', 'Step09'):
        assert step_path(tmp_path, name) == tmp_path / STEP_DEFAULTS[name]
        chosen = tmp_path / ('Visit one ' + name)
        args = SimpleNamespace(study=tmp_path, step=name, step_dir=chosen)
        with step_folder(args) as folder:
            assert folder == chosen
            (folder / 'artifact').write_bytes(b'keep')
        with step_folder(SimpleNamespace(study=tmp_path, step=name, step_dir=None)) as folder:
            assert (folder / 'artifact').read_bytes() == b'keep'
        with pytest.raises(ValueError, match='already uses'):
            register_step(tmp_path, name, tmp_path / ('Other ' + name))
    assert imaging_path(tmp_path) == tmp_path / 'Visit one Step04B'
    assert derivative_root(imaging_path(tmp_path)) == tmp_path / 'Visit one Step04B/derivatives'
    assert not (tmp_path / '03-imaging').exists()


def test_dry_run_does_not_create_the_folder_or_select_it(tmp_path):
    for name in ('Step04B', 'Step05'):
        args = SimpleNamespace(study=tmp_path, step=name, step_dir=tmp_path / 'Preview only', dry_run=True)
        with processing_folder(args) as folder:
            assert folder == args.step_dir
        assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('metadata', ['metadata', 'shared-metadata'])
def test_imaging_state_is_separate_from_participant_outputs(tmp_path, metadata):
    (tmp_path / metadata).mkdir()
    for step in ('Step04B', 'Step05'):
        output = tmp_path / f'Visit one {step}'
        args = SimpleNamespace(study=tmp_path, step=step, step_dir=output)
        state = tmp_path / metadata / 'imaging' / step
        with processing_folder(args) as folder:
            assert folder == state and (state / '.running.lock').is_file()
            assert processing_study(folder) == tmp_path
            assert public_output(folder) == step_path(tmp_path, step) == output
            assert json.loads((state / 'output.json').read_text()) == {'step': step, 'public_folder': output.name}
            with pytest.raises(ValueError, match='Another command'):
                with processing_folder(args):
                    pass
            (output / '999_S_9999').mkdir(parents=True)
            (state / 'cohort.json').write_text('{}')
        args.step_dir = None
        for args.dry_run in (True, False):
            with processing_folder(args) as folder:
                assert folder == processing_path(tmp_path, step) == state
                assert (state / 'cohort.json').read_text() == '{}'
        assert [p.name for p in output.iterdir()] == ['999_S_9999']
    assert imaging_path(tmp_path) == tmp_path / metadata / 'imaging/Step04B'


@pytest.mark.parametrize('conflict', ['unregistered', 'redirected', 'mixed', 'changed', 'missing'])
def test_imaging_state_conflicts_stop_before_reuse(tmp_path, conflict):
    args = SimpleNamespace(study=tmp_path, step='Step04B', step_dir=tmp_path / 'Prepared scans')
    if conflict == 'unregistered':
        state = tmp_path / 'shared-metadata/imaging/Step04B'
        state.mkdir(parents=True)
        (state / 'output.json').write_text(json.dumps({'step': args.step, 'public_folder': args.step_dir.name}))
    elif conflict == 'redirected':
        metadata = tmp_path / 'shared-metadata'
        metadata.mkdir()
        (metadata / 'imaging').symlink_to(tmp_path, target_is_directory=True)
    else:
        with processing_folder(args) as state:
            if conflict == 'mixed':
                args.step_dir.mkdir()
                (args.step_dir / 'cohort.json').write_text('{}')
            elif conflict == 'changed':
                (state / 'output.json').write_text('{}')
            else:
                (state / 'output.json').rename(state / 'saved.json')
    with pytest.raises(ValueError):
        with processing_folder(args):
            pass
    assert not (args.step_dir / '.running.lock').exists()


def test_imaging_retries_keep_existing_numbered_and_legacy_studies(tmp_path):
    for step, name, receipt in [('Step04B', 'Earlier scans', 'cohort.json'), ('Step05', 'Old XCP-D', 'xcpd.json')]:
        old = register_step(tmp_path, step, tmp_path / name)
        old.mkdir()
        (old / receipt).write_text('{}')
        with processing_folder(SimpleNamespace(study=tmp_path, step=step, step_dir=None)) as folder:
            assert folder == old == public_output(folder)
            assert processing_study(folder) == tmp_path
    assert not (tmp_path / 'shared-metadata/imaging').exists()


def test_previous_step_names_stay_pinned_on_retry(tmp_path):
    record = tmp_path / 'metadata/step-folders.json'
    record.parent.mkdir()
    record.write_text(json.dumps({'Step01': 'Step01', 'Step04A': 'Ready pairs'}))
    for key, name in [('Step01', 'Step01'), ('Step04A', 'Ready pairs')]:
        folder = tmp_path / name
        folder.mkdir()
        (folder / 'artifact').write_text('keep')
        assert register_step(tmp_path, key) == folder
        assert (folder / 'artifact').read_text() == 'keep'
        assert not (tmp_path / STEP_DEFAULTS[key]).exists()


def test_run_history_alone_does_not_redirect_a_new_study(tmp_path):
    (tmp_path / 'shared-metadata').mkdir()
    history = tmp_path / 'metadata/runs'
    history.mkdir(parents=True)
    register_step(tmp_path, 'Step01')
    assert (tmp_path / 'shared-metadata/step-folders.json').is_file()
    assert not (history.parent / 'step-folders.json').exists()
    (history.parent / 'current.json').touch()
    with pytest.raises(ValueError, match='Mixed study layouts'):
        step_path(tmp_path, 'Step01')


def test_mixed_study_stops_before_creating_a_second_record(tmp_path):
    record = tmp_path / 'metadata/step-folders.json'
    record.parent.mkdir()
    record.write_text('{"Step00": "Step00"}')
    (tmp_path / '01-collections').mkdir()
    with pytest.raises(ValueError, match='Mixed study layouts'):
        register_step(tmp_path, 'Step01')
    assert record.read_text() == '{"Step00": "Step00"}'
    assert not (tmp_path / 'shared-metadata').exists()


@pytest.mark.parametrize('name', ['metadata', 'collections', 'Step02', 'Step01', 'nested/output', '../outside',
                                   'work', 'derivatives', 'stEP05', 'review', '.git', 'LONI_download',
                                   '01-collections', '02-sourcedata', 'shared-clindata', 'shared-metadata', 'shared-review'])
def test_distinct_directories_only(tmp_path, name):
    with pytest.raises(ValueError):
        register_step(tmp_path, 'Step04B', tmp_path / name)
    assert not (tmp_path / 'shared-metadata/step-folders.json').exists()


def test_overlapping_or_redirected_output_is_not_adopted(tmp_path):
    prior = tmp_path / 'Existing output'
    prior.mkdir()
    file = prior / 'keep'
    file.write_bytes(b'private')
    with pytest.raises(ValueError, match='empty'):
        register_step(tmp_path, 'Step01', prior)
    target = register_step(tmp_path, 'Step04B', tmp_path / 'Prep one')
    with pytest.raises(ValueError, match='another step'):
        register_step(tmp_path, 'Step05', tmp_path / 'prep one')
    target.symlink_to(prior, target_is_directory=True)
    with pytest.raises(ValueError, match='redirected'):
        step_path(tmp_path, 'Step04B')
    assert file.read_bytes() == b'private'


@pytest.mark.parametrize('step, other', [('Step02', 'Step03'), ('Step03', 'Step02')])
def test_conversion_avoids_other_steps_and_inputs(tmp_path, step, other):
    reserved = register_step(tmp_path, 'Step04A', tmp_path / 'For review')
    for target in (reserved, reserved / 'nested', tmp_path / other, tmp_path / STEP_DEFAULTS[other],
                   tmp_path / 'Step08', tmp_path / 'Step08_export', tmp_path / 'collections', tmp_path / '02-sourcedata'):
        with pytest.raises(ValueError, match='reserved'):
            check_conversion_output(tmp_path, step, target)
    for name in (step, 'Other scans'):
        check_conversion_output(tmp_path, step, tmp_path / name)
    assert not reserved.exists()


def test_setup_record_cannot_point_outside_study(tmp_path):
    metadata = tmp_path / 'metadata'
    metadata.mkdir()
    record = metadata / 'step-folders.json'
    for contents in ({'Step01': '../elsewhere'}, {'Step07': 'QC', 'Step09': 'qc'}, {'Step01': 'Step03'}):
        record.write_text(json.dumps(contents))
        with pytest.raises(ValueError):
            step_path(tmp_path, 'Step01')


def test_only_a_finished_merge_selects_a_cohort(tmp_path):
    requested = tmp_path / 'Combined scans'
    with pytest.raises(RuntimeError):
        with reserve_step(tmp_path, 'Step06', requested):
            raise RuntimeError('failed merge')
    assert merged_study(tmp_path) == tmp_path
    with reserve_step(tmp_path, 'Step06', requested) as folder:
        receipt = folder / 'cohort/metadata/archive-merge.json'
        receipt.parent.mkdir(parents=True)
        receipt.write_text('{}')
    assert merged_study(tmp_path) == requested / 'cohort'
    assert imaging_path(tmp_path) == requested / 'cohort/03-imaging'
    assert step_path(tmp_path, 'Step07') == tmp_path / 'Step07_quality-control'
    receipt.rename(receipt.with_suffix('.moved'))
    with pytest.raises(ValueError, match='Complete Step 6'):
        merged_study(tmp_path)


def test_existing_study_keeps_its_original_outputs(tmp_path):
    imaging = tmp_path / '03-imaging'
    imaging.mkdir()
    (imaging / 'finalization.json').write_text('{}')
    (tmp_path / '01-selection').mkdir()
    assert step_path(tmp_path, 'Step01') == tmp_path / '01-selection'
    assert imaging_path(tmp_path) == step_path(tmp_path, 'Step05') == step_path(tmp_path, 'Step07') == imaging
    assert derivative_root(imaging) == tmp_path / 'derivatives'
    with pytest.raises(ValueError, match='resume'):
        register_step(tmp_path, 'Step07', tmp_path / 'Fresh review')
    assert not (tmp_path / 'Fresh review').exists()


def test_missing_bids_does_not_reserve_preparation_folder(tmp_path):
    study = tmp_path / 'study'
    (study / 'Step02').mkdir(parents=True)
    script = LAB / '🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py'
    result = subprocess.run([sys.executable, script, study, '--step-dir', study / 'First choice'],
                            capture_output=True, text=True)
    assert result.returncode == 1
    assert 'Missing BIDS directory' in result.stderr
    assert not (study / 'First choice').exists()
    assert step_path(study, 'Step04A', study / 'New choice') == study / 'New choice'


@pytest.mark.parametrize('earlier', [False, True])
def test_readme_handoff_uses_custom_selection_and_preparation_paths(tmp_path, scan_inputs, earlier):
    study = tmp_path / 'private study with spaces'
    scan_inputs(study)
    if not earlier:
        (study / 'collections').rename(study / '01-collections')
        (study / 'LONI_download/clindata').rename(study / 'shared-clindata')
        (study / 'LONI_download').rmdir()
    jobs = [('🔴01-selection', 'Step01_selection', 'Chosen scans'), ('🔴03-bids', 'Step03_BIDS', 'BIDS copy'),
            ('🔴04-preprocessing-fMRIPrep/a-preparation', 'Step04A_preparation', 'Ready pairs')]
    for directory, default, custom in jobs:
        contents = (LAB / directory / 'README.md').read_text()
        block = re.search(r'`{3}sh\n(.*?)\n`{3}', contents, re.S)[1]
        command = block.replace('REPO="/path/to/adni-data-pipeline"', 'REPO=' + shlex.quote(str(LAB.parent)))
        command = command.replace('ADNI_WORK_DIR="/path/to/adni-work"', 'ADNI_WORK_DIR=' + shlex.quote(str(study)))
        command = command.replace('"$REPO/RS-fMRI+T1/.venv/bin/python"', shlex.quote(sys.executable))
        command = command.replace(f'STEP_NAME="{default}"', 'STEP_NAME=' + shlex.quote(custom))
        if directory.endswith('/a-preparation'):
            command = command.replace('PREVIOUS_STEP="Step03_BIDS"', 'PREVIOUS_STEP=' + shlex.quote('BIDS copy'))
        subprocess.run(['sh', '-ec', command], cwd=tmp_path, check=True)
        assert (study / custom).is_dir() and not (study / default).exists()
    metadata = study / ('metadata' if earlier else 'shared-metadata')
    assert (metadata / 'bids_session_mapping.tsv').is_file()
    assert not (metadata / 'current.json').exists()
    assert not (study / ('shared-metadata' if earlier else 'metadata')).exists()
    receipt = study / 'Ready pairs/binding/07.binding-receipt.json'
    assert receipt.is_file()
    mapping = study / 'BIDS copy/sub-999S9999/sub-999S9999_mapping.json'
    assert any(item['path'] == str(mapping) for item in json.loads(receipt.read_text())['inputs'].values())
    selection = json.loads(receipt.read_text())['inputs']['pairing_receipt']['path']
    assert Path(selection) == study / 'Chosen scans/images/07.run-manifest.json'
    assert not (receipt.parent / 'records').exists()
    assert not (study / 'BIDS copy/adni_verification.json').exists()
