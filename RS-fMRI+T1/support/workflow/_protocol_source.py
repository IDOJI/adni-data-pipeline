"""Identify repository-owned protocol sources without an upstream Git checkout.

The import manifest records origin, not a permanent ban on editing the code.
Reviewed source changes become the ordinary parent-repository Git baseline.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess


def _git(repository, *args):
    return subprocess.check_output(['git', '-C', str(repository), *args])


def stage_code_directories(root, *, include_installation=True):
    """Find executable folders for source checks, including both parts of Step 4."""
    pattern = '🔴0[0-9]-*/code' if include_installation else '🔴0[1-9]-*/code'
    return sorted([*root.glob(pattern), *root.glob('🔴04-preprocessing-fMRIPrep/*/code')])


def source_layout(root):
    """Label current files for provenance. Execution never consults this map."""
    manifest = root / 'support/config/protocol_files.json'
    if manifest.resolve() != manifest:
        raise ValueError('Protocol file manifest is redirected')
    names = json.loads(manifest.read_text())
    if not isinstance(names, dict) or not names:
        raise ValueError('Expected a nonempty protocol file manifest')
    files = {}
    seen = set()
    for filename, original in names.items():
        for name in (filename, original):
            if (not isinstance(name, str) or not name or Path(name).is_absolute()
                    or '..' in Path(name).parts or Path(name).as_posix() != name):
                raise ValueError(f'Invalid protocol path: {name}')
        path = root / filename
        if path.resolve() != path:
            raise ValueError(f'Protocol source is redirected: {filename}')
        if original in seen:
            raise ValueError(f'Duplicate protocol identity: {original}')
        seen.add(original)
        files[path] = original
    return files


def inspect_protocol(root=None, *, require_clean=True):
    root = Path(root or Path(__file__).resolve().parents[2]).resolve()
    repository = root.parent
    origin = json.loads((root / 'support/config/upstream.lock.json').read_text())
    if origin.get('distribution') != 'integrated-source':
        raise ValueError('Expected the integrated protocol source distribution')
    relative = Path(origin['path'])
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError('Protocol source path must remain inside RS-fMRI+T1')
    protocol = root / 'support' / relative
    if protocol.is_symlink() or not protocol.is_dir():
        raise ValueError('Integrated protocol source directory is missing or redirected')
    canonical = source_layout(root)
    # Include new, unlisted code in the review boundary, even before it is staged.
    directories = [protocol, *stage_code_directories(root)]
    guides = [path for path in canonical if not any(path.is_relative_to(d) for d in directories)]
    scope = [str(path.relative_to(repository)) for path in directories + guides]
    rows = _git(repository, 'ls-files', '--stage', '-z', '--', *scope).split(b'\0')
    entries = {}
    optional_sources = {}
    for row in rows:
        if not row:
            continue
        fields, path = row.split(b'\t', 1)
        mode, blob, stage = fields.decode().split()
        if mode == '160000':
            atlas = root / '🔴05-postprocessing-XCP-D/code/atlas_bold'
            entry = repository / path.decode()
            if entry.parent != atlas / '01_sources' or stage != '0':
                raise ValueError('Unexpected submodule outside the atlas source library')
            local_name = 's11_atlas_bold/' + entry.relative_to(atlas).as_posix()
            optional_sources[local_name] = blob
            continue
        if mode not in {'100644', '100755'} or stage != '0':
            raise ValueError('Protocol contains an unsupported entry or unresolved Git conflict')
        entries[path.decode()] = (mode, blob)
    if not entries:
        raise ValueError('Integrated protocol files are not tracked by the parent repository')
    # Compare with HEAD as well as the index: staging an edit must not make an
    # uncommitted runner eligible for a deployment receipt.
    controls = [root / 'support/config/protocol_files.json']
    changed = _git(repository, 'diff', 'HEAD', '--name-only', '-z', '--', *scope,
                   *(str(path.relative_to(repository)) for path in controls))
    untracked = _git(repository, 'ls-files', '--others', '--exclude-standard', '-z', '--', *scope)
    dirty_names = {name.decode()
                   for name in (changed + untracked).split(b'\0') if name}
    import_manifest = json.loads((root / 'support/config/protocol_sources.json').read_text())
    history = json.loads((root / 'support/config/protocol_history.json').read_text())
    if (import_manifest['upstream_commit'] != origin['commit']
            or history['baseline_commit'] != origin['commit']
            or history['commit_count'] != len(history['commits'])):
        raise ValueError('Protocol origin/history metadata disagree')
    history_commits = {item['commit'] for item in history['commits']}
    if origin['commit'] not in history_commits:
        raise ValueError('Protocol baseline is absent from the preserved history index')
    source_hashes = {}
    modified = []
    dirty = set(dirty_names)
    for name, (mode, expected_blob) in sorted(entries.items()):
        path = repository / name
        if path.resolve() != path or not path.is_file():
            raise ValueError('Integrated protocol file is missing or redirected: ' + name)
        data = path.read_bytes()
        local_name = canonical.get(path, path.relative_to(root).as_posix())
        if local_name in source_hashes:
            raise ValueError(f'Duplicate protocol identity: {local_name}')
        digest = hashlib.sha256(data).hexdigest()
        source_hashes[local_name] = {'mode': mode, 'sha256': digest}
        blob = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
        executable = bool(path.stat().st_mode & 0o111)
        if blob != expected_blob or executable != (mode == '100755'):
            dirty.add(local_name)
        original = import_manifest['files'].get(local_name)
        if original is None or digest != original['sha256']:
            modified.append(local_name)
    for name in ('LICENSE', 'CITATION.cff'):
        if name not in source_hashes:
            raise ValueError('Required protocol attribution is missing: ' + name)
    if source_hashes['LICENSE']['sha256'] != import_manifest['files']['LICENSE']['sha256']:
        raise ValueError('Preserve the original protocol GPL license text')
    # Old initialized clones may retain their inert .git pointer for an active
    # legacy worker. It is not consulted for identity, source selection or Git IO.
    if require_clean and dirty:
        raise ValueError('Integrated protocol has uncommitted source changes: ' + ', '.join(sorted(dirty)))
    for path in canonical:
        if path.relative_to(repository).as_posix() not in entries:
            raise ValueError(f'Mapped protocol file is missing from the index: {path}')
    identity = hashlib.sha256(json.dumps({'owned_files': source_hashes, 'optional_sources': optional_sources}, sort_keys=True).encode()).hexdigest()
    return {
        'distribution': 'integrated-source',
        'upstream_commit': origin['commit'],
        'repository_commit': _git(repository, 'rev-parse', 'HEAD').decode().strip(),
        'protocol_clean': not dirty,
        'protocol_source_sha256': identity,
        'protocol_files': len(source_hashes),
        'optional_source_commits': optional_sources,
        'modified_from_import': sorted(modified),
        'uncommitted_protocol_files': sorted(dirty),
        'original_history_commits': history['commit_count'],
        'legacy_git_metadata_present': (protocol / '.git').exists(),
        'scientific_validation': 'not_established_by_source_checks',
    }


def qc_script(protocol, name):
    """Locate the historical QC sources for archived migration hash checks."""
    scripts = {
        'summarize_motion_from_confounds': '_06_02_summarize_motion_from_confounds.py',
        'extract_euler_from_freesurfer': '_06_03_extract_euler_from_freesurfer.py',
        'finalize_inclusion': '_06_04_finalize_inclusion.py',
    }
    return Path(protocol).parents[1] / '🔴07-quality-control/code' / scripts[name]
