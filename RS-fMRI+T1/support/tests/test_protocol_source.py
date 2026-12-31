"""Native-source provenance, ordinary Git edits and runtime integrity contracts."""
import importlib.util
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('owned_protocol_source', ROOT / 'support/workflow/_protocol_source.py')
source = importlib.util.module_from_spec(spec)
spec.loader.exec_module(source)


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


@pytest.fixture
def checkout(tmp_path):
    repo = tmp_path / 'repository'
    root = repo / 'RS-fMRI+T1'
    # A new checkout contains today's owned source. The historical import manifest
    # also lists files that were subsequently archived or replaced.
    stage_roots = sorted(path.name for path in ROOT.glob('🔴0[0-9]-*') if path.is_dir())
    pins = {}
    for entry in git(ROOT, 'ls-files', '--stage', '-z', '--', 'support/config/', 'support/pipeline/', 'support/reproducibility/thread_trials/',
                     'support/docs/00_21_compare_thread_settings.md', 'legacy/volume_workflow/', *stage_roots).split(b'\0'):
        if entry.startswith(b'160000 '):
            header, name = entry.decode().split('\t', 1)
            pins[name] = header.split()[1]
        if not entry.startswith((b'100644 ', b'100755 ')):
            continue
        name = entry.split(b'\t', 1)[1].decode()
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
    (repo / '.gitignore').write_text('__pycache__/\n')
    git(repo, 'init', '-q')
    git(repo, 'add', '-f', '.')
    for name, commit in pins.items():
        (root / name).mkdir(parents=True, exist_ok=True)
        git(repo, 'update-index', '--add', '--cacheinfo', '160000', commit, 'RS-fMRI+T1/' + name)
    git(repo, '-c', 'user.name=Test', '-c', 'user.email=synthetic@example.invalid',
        'commit', '-qm', 'Synthetic native-source fixture')
    return repo, root


def test_fresh_native_checkout_needs_no_upstream_git_or_network(checkout):
    repo, root = checkout
    assert not (root / 'support/pipeline/.git').exists()
    result = source.inspect_protocol(root)
    assert result['distribution'] == 'integrated-source'
    assert result['protocol_clean']
    assert result['protocol_files'] == source.inspect_protocol(ROOT)['protocol_files']
    assert (root / '🔴02-dicom-to-nifti/code/_02_03_convert_dicom.py').is_file()
    assert not (root / '🔴03-bids/dcm2niix').exists()
    assert not (root / '🔴01-selection/setup_account').exists()
    atlas = root / '🔴05-postprocessing-XCP-D/code/atlas_bold'
    locks = json.loads((atlas / 'sources.lock.json').read_text())['sources']
    assert result['optional_source_commits'] == {
        's11_atlas_bold/' + spec['path']: spec['commit'] for spec in locks.values()}
    assert len(result['optional_source_commits']) == 4
    assert result['original_history_commits'] == 153
    assert result['repository_commit'] == git(repo, 'rev-parse', 'HEAD').decode().strip()


def test_owned_code_can_change_without_repinning_original_commit(checkout):
    repo, root = checkout
    path = root / '🔴07-quality-control/code/optional/imaging/06_02_summarize_motion_from_confounds.py'
    original = source.inspect_protocol(root)
    path.write_text(path.read_text() + '\n# Synthetic reviewed edit.\n')
    with pytest.raises(ValueError, match='uncommitted source'):
        source.inspect_protocol(root)
    git(repo, 'add', str(path))
    with pytest.raises(ValueError, match='uncommitted source'):
        source.inspect_protocol(root)
    git(repo, '-c', 'user.name=Test', '-c', 'user.email=synthetic@example.invalid',
        'commit', '-qm', 'Synthetic reviewed source change')
    changed = source.inspect_protocol(root)
    assert changed['protocol_clean']
    assert changed['protocol_source_sha256'] != original['protocol_source_sha256']
    assert changed['upstream_commit'] == original['upstream_commit']
    assert 's8_final_qc/summarize_motion_from_confounds.py' in changed['modified_from_import']


def test_current_sources_have_one_stable_identity_and_ignore_navigation(checkout):
    repo, root = checkout
    before = source.inspect_protocol(root)
    names = source.source_layout(root)
    assert names[root / '🔴02-dicom-to-nifti/code/_02_03_convert_dicom.py'].endswith('/convert.py')
    assert all(path.is_file() and not path.is_symlink() for path in names)
    (root / '🔴01-selection/README.md').write_text('# Navigation only\\n')
    after = source.inspect_protocol(root)
    assert before['protocol_source_sha256'] == after['protocol_source_sha256']
    assert after['uncommitted_documentation_files'] == ['RS-fMRI+T1/🔴01-selection/README.md']


def test_provenance_rejects_invalid_and_ambiguous_names(checkout):
    repo, root = checkout
    manifest = root / 'support/config/protocol_files.json'
    names = json.loads(manifest.read_text())
    manifest.write_text(json.dumps({**names, '../outside': 'run.py'}))
    with pytest.raises(ValueError, match='Invalid protocol path'):
        source.inspect_protocol(root)
    manifest.write_text(json.dumps({**names, 'extra.py': 'LICENSE'}))
    with pytest.raises(ValueError, match='Duplicate protocol identity'):
        source.inspect_protocol(root)
    manifest.write_text(json.dumps(names))
    with pytest.raises(ValueError, match='uncommitted source'):
        source.inspect_protocol(root)


def test_redirected_source_cannot_stand_in_for_a_real_module(checkout):
    repo, root = checkout
    path = root / '🔴02-dicom-to-nifti/code/_02_03_convert_dicom.py'
    target = repo / 'copy.py'
    path.rename(target)
    path.symlink_to(target)
    with pytest.raises(ValueError, match='redirected'):
        source.inspect_protocol(root)


def test_untracked_source_and_staged_deletion_are_rejected(checkout):
    repo, root = checkout
    protocol = root / 'support/pipeline'
    extra = protocol / 'utils/unreviewed.py'
    extra.write_text('# Synthetic unreviewed module.\n')
    with pytest.raises(ValueError, match='uncommitted source'):
        source.inspect_protocol(root)
    extra.unlink()
    for name in ('🔴01-selection/code/source_qc', '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/internal/session_qc',
                 '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/internal/sessionwise_preprocessing'):
        extra = root / name / 'unreviewed.py'
        extra.write_text('# Synthetic unreviewed module in a canonical method directory.\n')
        with pytest.raises(ValueError, match='uncommitted source'):
            source.inspect_protocol(root)
        extra.unlink()
    git(repo, 'rm', str(protocol / 'utils/_00_02_config_tools.py'))
    with pytest.raises(ValueError, match='uncommitted source'):
        source.inspect_protocol(root)


def test_missing_source_and_changed_license_are_rejected(checkout):
    repo, root = checkout
    protocol = root / 'support/pipeline'
    file = protocol / 'LICENSE'
    original = file.read_bytes()
    file.write_text('synthetic incompatible replacement')
    with pytest.raises(ValueError, match='GPL license'):
        source.inspect_protocol(root)
    file.write_bytes(original)
    (protocol / 'CITATION.cff').unlink()
    with pytest.raises(ValueError, match='missing'):
        source.inspect_protocol(root)


def test_inert_legacy_marker_is_not_a_runtime_dependency(checkout):
    repo, root = checkout
    before = source.inspect_protocol(root)
    marker = root / 'support/pipeline/.git'
    marker.write_text('gitdir: /nonexistent/legacy-metadata\n')
    after = source.inspect_protocol(root)
    assert after['legacy_git_metadata_present']
    assert after['protocol_source_sha256'] == before['protocol_source_sha256']


def test_origin_manifest_and_history_index_are_consistent(checkout):
    repo, root = checkout
    path = root / 'support/config/protocol_history.json'
    history = json.loads(path.read_text())
    history['commit_count'] += 1
    path.write_text(json.dumps(history))
    with pytest.raises(ValueError, match='metadata disagree'):
        source.inspect_protocol(root)


def test_import_contains_source_and_attribution_instead_of_subject_results():
    manifest = json.loads((ROOT / 'support/config/protocol_sources.json').read_text())
    assert manifest['files']['LICENSE']
    assert manifest['files']['CITATION.cff']
    assert all(Path(name).suffix not in {'.csv', '.tsv', '.nii', '.gz', '.png', '.svg', '.html', '.ipynb'}
               for name in manifest['files'])


def test_sample_size_rendering_uses_explicit_synthetic_input(tmp_path):
    path = ROOT / '🔴07-quality-control/code/optional/cohort_reports/06_09_make_sample_size_table.py'
    spec = importlib.util.spec_from_file_location('integrated_sample_size', path)
    module = importlib.util.module_from_spec(spec)
    import sys
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    manifest = tmp_path / 'synthetic_stages.tsv'
    manifest.write_text('stage\tfolder\tdescription\tcount_from\tsubjects\tsessions\n'
                        'Synthetic start\ts3/\tSynthetic fixture only\t\t10\t20\n'
                        'Synthetic final\ts8/\tSynthetic fixture only\t\t8\t15\n')
    stages = module.load_stages(manifest, 'sub', 'ses')
    assert stages[-1].dropped_str == '2/5'
    assert 'Synthetic final' in module.render_markdown(stages)


def test_notebook_reference_copies_have_no_recorded_execution_outputs():
    import hashlib
    manifest = json.loads((ROOT / 'support/config/protocol_notebooks.json').read_text())
    assert len(manifest['notebooks']) == 5
    for record in manifest['notebooks']:
        path = ROOT / record['export_path']
        assert hashlib.sha256(path.read_bytes()).hexdigest() == record['export_sha256']
        notebook = json.loads(path.read_text())
        assert notebook['metadata']['source_import']['original_blob'] == record['original_blob']
        for cell in notebook['cells']:
            if cell['cell_type'] == 'code':
                assert cell['outputs'] == [] and cell['execution_count'] is None


def test_reader_changes_do_not_block_doctor_or_change_identity(checkout, monkeypatch):
    repo, root = checkout
    doctor = runpy.run_path(str(ROOT / 'support/workflow/00_03_inspect_pipeline.py'))['doctor']
    monkeypatch.setitem(doctor.__globals__, 'ROOT', root)
    before = doctor()
    paths = [root / 'support/pipeline/00_11_troubleshooting.md',
             root / '🔴05-postprocessing-XCP-D/code/README.md',
             root / '🔴09-harmonization/docs/07_01_fit_fc_harmonization.md',
             root / 'support/pipeline/utils/README.md']
    paths[0].write_text('# Troubleshooting')
    git(repo, 'add', str(paths[0]))
    paths[1].write_text('# Scripts')
    paths[2].unlink()
    paths[3].write_text('# Utilities')
    for staged in (False, True):
        if staged:
            git(repo, 'add', '-A')
        result = doctor()
        assert result['protocol_clean'] and result['protocol_source_version'] == 2
        assert result['uncommitted_documentation_files'] == sorted(p.relative_to(repo).as_posix() for p in paths)
        assert result['protocol_source_sha256'] == before['protocol_source_sha256']
    git(repo, '-c', 'user.name=Test', '-c', 'user.email=synthetic@example.invalid',
        'commit', '-qm', 'Synthetic reader edits')
    assert doctor()['protocol_source_sha256'] == before['protocol_source_sha256']


def test_guide_does_not_hide_unreviewed_inputs(checkout):
    repo, root = checkout
    guide = root / 'support/pipeline/README.md'
    guide.write_text('# Prose')
    for name in ('support/pipeline/utils/unknown.md', 'support/config/unknown.json', 'support/pipeline/new.py'):
        path = root / name
        path.write_text('new')
        with pytest.raises(ValueError, match=name):
            source.inspect_protocol(root)
        path.unlink()
    for name in ('support/config/preprocessing_images.json', 'support/pipeline/CITATION.md',
                 'support/pipeline/utils/_00_02_config_tools.py'):
        path = root / name
        data = path.read_bytes()
        path.write_bytes(data + b'\n')
        git(repo, 'add', str(path))
        path.write_bytes(data)
        with pytest.raises(ValueError, match=name):
            source.inspect_protocol(root)
        git(repo, 'restore', '--staged', str(path))
        path.unlink()
        with pytest.raises(ValueError, match=name):
            source.inspect_protocol(root)
        path.write_bytes(data)


def test_redirected_and_executable_guides_are_rejected(checkout):
    repo, root = checkout
    guide = root / 'support/pipeline/README.md'
    module = root / 'support/pipeline/utils/_00_02_config_tools.py'
    mode = module.stat().st_mode
    module.chmod(mode ^ 0o111)
    with pytest.raises(ValueError, match=module.name):
        source.inspect_protocol(root)
    module.chmod(mode)
    guide.chmod(0o755)
    with pytest.raises(ValueError, match='executable'):
        source.inspect_protocol(root)
    git(repo, 'update-index', '--chmod=+x', str(guide))
    guide.chmod(0o644)
    with pytest.raises(ValueError, match='executable'):
        source.inspect_protocol(root)
    git(repo, 'restore', '--staged', str(guide))
    guide.unlink()
    guide.symlink_to('LICENSE')
    with pytest.raises(ValueError, match='redirected'):
        source.inspect_protocol(root)
