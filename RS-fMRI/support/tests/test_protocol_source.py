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
spec = importlib.util.spec_from_file_location('owned_protocol_source', ROOT / 'support/workflow/protocol_source.py')
source = importlib.util.module_from_spec(spec)
spec.loader.exec_module(source)


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


@pytest.fixture
def checkout(tmp_path):
    repo = tmp_path / 'repository'
    root = repo / 'RS-fMRI'
    # A new checkout contains today's owned source. The historical import manifest
    # also lists files that were subsequently archived or replaced.
    layout = json.loads((ROOT / 'support/config/stage-paths.json').read_text())
    stage_roots = sorted({Path(path).parts[0] for path in layout.values()})
    pins = {}
    for entry in git(ROOT, 'ls-files', '--stage', '-z', '--', 'support/pipeline/', *stage_roots).split(b'\0'):
        if entry.startswith(b'160000 '):
            header, name = entry.decode().split('\t', 1)
            pins[name] = header.split()[1]
        if not entry.startswith((b'100644 ', b'100755 ')):
            continue
        name = entry.split(b'\t', 1)[1].decode()
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
    config = root / 'support/config'
    config.mkdir()
    for name in ('stage-paths.json', 'legacy-paths.json', 'upstream.lock.json', 'protocol_sources.json', 'protocol_history.json'):
        shutil.copy2(ROOT / 'support/config' / name, config / name)
    git(repo, 'init', '-q')
    git(repo, 'add', '-f', '.')
    for name, commit in pins.items():
        (root / name).mkdir(parents=True, exist_ok=True)
        git(repo, 'update-index', '--add', '--cacheinfo', '160000', commit, 'RS-fMRI/' + name)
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
    assert (root / '02-bids/code/02_03_convert_dicom.py').is_file()
    assert not (root / '02-bids/dcm2niix').exists()
    assert not (root / '01-selection/setup_account').exists()
    atlas = root / '04-postprocessing/code/atlas_bold'
    locks = json.loads((atlas / 'sources.lock.json').read_text())['sources']
    assert result['optional_source_commits'] == {
        's11_atlas_bold/' + spec['path']: spec['commit'] for spec in locks.values()}
    assert len(result['optional_source_commits']) == 4
    assert result['original_history_commits'] == 153
    assert result['repository_commit'] == git(repo, 'rev-parse', 'HEAD').decode().strip()


def test_owned_code_can_change_without_repinning_original_commit(checkout):
    repo, root = checkout
    path = root / '06-quality-control/code/06_02_summarize_motion_from_confounds.py'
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


def test_flattening_keeps_source_identity_and_excludes_other_stage_files(checkout):
    repo, root = checkout
    original = source.inspect_protocol(root)
    number = '02_03_convert_dicom.py'
    flat = root / '02-bids/code' / number
    method = root / '02-bids/dcm2niix'
    method.mkdir()
    old = method / number
    flat.rename(old)
    # Reproduce the prior numbered method-directory layout without editing bytes.
    alias_path = root / 'support/config/legacy-paths.json'
    aliases = json.loads(alias_path.read_text())
    aliases.pop('02-bids/dcm2niix/' + number)
    for key, target in aliases.items():
        if target == str(flat.relative_to(root)):
            aliases[key] = str(old.relative_to(root))
    alias_path.write_text(json.dumps(aliases))
    git(repo, 'add', '-A')
    git(repo, '-c', 'user.name=Test', '-c', 'user.email=synthetic@example.invalid',
        'commit', '-qm', 'Synthetic path-only relocation')
    stage = root / '02-bids'
    (stage / 'unrelated.md').write_text('Independent stage documentation')
    (stage / 'code/02_00_prepare_bids.py').write_text('# Unrelated study entry point')
    relocated = source.inspect_protocol(root)
    for field in ('protocol_source_sha256', 'protocol_files', 'modified_from_import'):
        assert relocated[field] == original[field]


def test_preprocessing_task_folders_preserve_the_original_method_inventory(checkout):
    repo, root = checkout
    grouped = source.inspect_protocol(root)
    config = root / 'support/config/legacy-paths.json'
    aliases = json.loads(config.read_text())
    code = Path('03-preprocessing/code')
    moves = {old: new for old, new in aliases.items()
             if Path(old).parent == code and Path(new).parent != code and Path(new).name == Path(old).name}
    assert len(moves) == 16
    # Recreate the previous flat layout with identical working bytes and modes.
    reverse = {new: old for old, new in moves.items()}
    for old, new in moves.items():
        (root / new).rename(root / old)
    config.write_text(json.dumps({old: reverse.get(new, new) for old, new in aliases.items() if old not in moves}))
    git(repo, 'add', '-A')
    git(repo, '-c', 'user.name=Test', '-c', 'user.email=synthetic@example.invalid',
        'commit', '-qm', 'Synthetic flat preprocessing layout')
    flat = source.inspect_protocol(root)
    for field in ('protocol_files', 'protocol_source_sha256', 'modified_from_import', 'optional_source_commits'):
        assert flat[field] == grouped[field]


def test_preprocessing_setup_preserves_older_direct_and_chained_links(tmp_path):
    setup = runpy.run_path(str(ROOT / 'support/00_00_setup.py'))['setup']
    stage = Path('03-preprocessing')
    config = tmp_path / 'support/config'
    config.mkdir(parents=True)
    (config / 'stage-paths.json').write_text('{}')
    actual = json.loads((ROOT / 'support/config/legacy-paths.json').read_text())
    links = {}
    for old in ('mriqc/adni_mriqc.slurm', 'mriqc/adni_outlier_pipeline.R'):
        target = Path(actual[str(stage / old)])
        current = tmp_path / target
        current.parent.mkdir(exist_ok=True, parents=True)
        current.write_text('synthetic source')
        previous = stage / 'code' / target.name
        indirect = stage / target.name
        historic = stage / old
        for alias in (previous, indirect, historic):
            links[str(alias)] = str(target)
        (tmp_path / historic).parent.mkdir(exist_ok=True)
        retired = tmp_path / stage / 'code/statmind' / target.name
        (tmp_path / historic).symlink_to(os.path.relpath(retired, (tmp_path / historic).parent))
        (tmp_path / indirect).symlink_to(os.path.relpath(tmp_path / previous, (tmp_path / indirect).parent))
    (config / 'legacy-paths.json').write_text(json.dumps(links))
    assert setup(tmp_path) == 4
    assert setup(tmp_path) == 0
    assert not (tmp_path / stage / 'code/statmind').exists()
    for alias, target in links.items():
        assert (tmp_path / alias).resolve() == tmp_path / target


def test_redirected_canonical_source_and_generated_alias_are_rejected(checkout):
    _, root = checkout
    canonical = root / '02-bids/code/02_03_convert_dicom.py'
    other = canonical.with_name('replacement.py')
    canonical.rename(other)
    canonical.symlink_to(other.name)
    with pytest.raises(ValueError, match='redirected'):
        source.inspect_protocol(root, require_clean=False)
    canonical.unlink()
    other.rename(canonical)
    alias = root / '02-bids/dcm2niix/convert.py'
    alias.parent.mkdir()
    alias.symlink_to(root / '02-bids/code/02_00_prepare_bids.py')
    with pytest.raises(ValueError, match='redirected'):
        source.inspect_protocol(root, require_clean=False)


def test_numbered_method_guide_keeps_its_historical_identity(checkout):
    repo, root = checkout
    numbered = source.inspect_protocol(root)
    alias_path = root / 'support/config/legacy-paths.json'
    aliases = json.loads(alias_path.read_text())
    historical_name = '01-selection/source_qc/README.md'
    canonical_name = aliases.pop(historical_name)
    (root / historical_name).parent.mkdir(parents=True, exist_ok=True)
    (root / canonical_name).rename(root / historical_name)
    for key, target in aliases.items():
        if target == canonical_name:
            aliases[key] = historical_name
    alias_path.write_text(json.dumps(aliases))
    git(repo, 'add', '-A')
    git(repo, '-c', 'user.name=Test', '-c', 'user.email=synthetic@example.invalid',
        'commit', '-qm', 'Synthetic original method documentation path')
    (root / '01-selection/README.md').write_text('# A separate GitHub stage index\n')
    (root / '01-selection/code/source_qc/README.md').write_text('Updated script descriptions\n')
    previous = source.inspect_protocol(root)
    for field in ('protocol_files', 'protocol_source_sha256', 'modified_from_import'):
        assert previous[field] == numbered[field]


def test_untracked_source_and_staged_deletion_are_rejected(checkout):
    repo, root = checkout
    protocol = root / 'support/pipeline'
    extra = protocol / 'utils/unreviewed.py'
    extra.write_text('# Synthetic unreviewed module.\n')
    with pytest.raises(ValueError, match='uncommitted source'):
        source.inspect_protocol(root)
    extra.unlink()
    for name in ('01-selection/code/source_qc', '02-bids/code/post_clinica_qc',
                 '03-preprocessing/code/sessionwise_preprocessing'):
        extra = root / name / 'unreviewed.py'
        extra.write_text('# Synthetic unreviewed module in a canonical method directory.\n')
        with pytest.raises(ValueError, match='uncommitted source'):
            source.inspect_protocol(root)
        extra.unlink()
    git(repo, 'rm', str(protocol / 'utils/00_02_config_tools.py'))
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
    manifest = json.loads((ROOT / '03_config/protocol_sources.json').read_text())
    assert manifest['files']['LICENSE']
    assert manifest['files']['CITATION.cff']
    assert all(Path(name).suffix not in {'.csv', '.tsv', '.nii', '.gz', '.png', '.svg', '.html', '.ipynb'}
               for name in manifest['files'])


def test_sample_size_rendering_uses_explicit_synthetic_input(tmp_path):
    path = ROOT / 'pipeline/s8_final_qc/make_sample_size_table.py'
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
    manifest = json.loads((ROOT / '03_config/protocol_notebooks.json').read_text())
    assert len(manifest['notebooks']) == 5
    for record in manifest['notebooks']:
        path = ROOT / record['export_path']
        assert hashlib.sha256(path.read_bytes()).hexdigest() == record['export_sha256']
        notebook = json.loads(path.read_text())
        assert notebook['metadata']['source_import']['original_blob'] == record['original_blob']
        for cell in notebook['cells']:
            if cell['cell_type'] == 'code':
                assert cell['outputs'] == [] and cell['execution_count'] is None
