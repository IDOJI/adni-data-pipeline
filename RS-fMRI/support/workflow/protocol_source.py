"""Identify repository-owned protocol sources without an upstream Git checkout.

The import manifest records origin, not a permanent ban on editing the code.
Reviewed source changes become the ordinary parent-repository Git baseline.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess


def _git(repository, *args):
    return subprocess.check_output(['git', '-C', str(repository), *args])


def source_layout(root, protocol, layout, aliases):
    """Map physical files back to their upstream names, including flattened methods."""
    stages = {'01-selection', '02-dicom-to-nifti', '03-bids', '04-preprocessing', '05-postprocessing',
              '06-export', '07-quality-control', '08-harmonization'}
    directories = {protocol: ''}
    # Historical directories can contain real files in older checkouts or only
    # compatibility links (or nothing) in the code/docs layout.
    methods = {protocol: (protocol, (protocol,), '')}
    for legacy, destination in layout.items():
        previous = root / destination
        if previous.parent.name not in stages or previous.parent.parent != root:
            raise ValueError('Invalid stage compatibility path: ' + legacy)
        code = previous.parent / 'code'
        source_dirs = (previous, code / previous.name)
        for directory in source_dirs:
            if directory.resolve() != directory or (directory.exists() and not directory.is_dir()):
                raise ValueError(f'Protocol method is missing or redirected: {directory}')
            directories[directory] = legacy + '/'
            methods[directory] = (previous, source_dirs, legacy + '/')

    names = {}
    flattened = set()
    mapped_methods = set()
    for old_name, current_name in aliases.items():
        old, current = root / old_name, root / current_name
        for directory, (previous, source_dirs, original) in methods.items():
            if not old.is_relative_to(directory):
                continue
            stage = previous.parent
            flat_dirs = {stage / 'docs', stage / 'code'}
            if stage == root / '04-preprocessing':
                # These task folders contain scripts from several upstream methods.
                flat_dirs.update({stage / 'code/slurm', stage / 'code/diagnostics'})
            if previous != protocol and current.parent in flat_dirs:
                # Main stage commands and guides stay outside the method unless
                # a historical source in this method explicitly maps to them.
                flattened.add(current)
            elif not any(current.is_relative_to(parent) for parent in source_dirs):
                raise ValueError(f'Protocol alias escapes its method: {old_name}')
            if '..' in old.parts or '..' in current.parts or current.resolve() != current:
                raise ValueError(f'Protocol source is missing or redirected: {current_name}')
            if (old.is_symlink() or old.exists()) and old.resolve() != current:
                raise ValueError(f'Historical protocol alias is redirected: {old_name}')
            names.setdefault(current, set()).add(original + old.relative_to(directory).as_posix())
            mapped_methods.add(previous)
            break

    for previous, source_dirs, _ in set(methods.values()):
        if previous not in mapped_methods and not any(path.is_dir() for path in source_dirs):
            raise ValueError(f'Missing protocol method: {previous}')

    canonical = {}
    for path, candidates in names.items():
        # A flattened file may have both its numbered and pre-numbering aliases.
        original = {name for name in candidates if not re.match(r'^\d{2}_\d{2}_', Path(name).name)}
        # A tracked file may also still use its original name in a method
        # directory, while a newer numbered name is already an alias.
        if not original and not re.match(r'^\d{2}_\d{2}_', path.name):
            method = next((d for d in directories if path.is_relative_to(d)), None)
            if method is not None:
                original = {directories[method] + path.relative_to(method).as_posix()}
        choices = original or candidates
        if len(choices) != 1:
            raise ValueError(f'Ambiguous historical protocol name for {path}')
        canonical[path] = choices.pop()
    return directories, flattened, canonical


def inspect_protocol(root=None, *, require_clean=True):
    root = Path(root or Path(__file__).resolve().parents[2]).resolve()
    repository = root.parent
    origin = json.loads((root / 'support/config/upstream.lock.json').read_text())
    if origin.get('distribution') != 'integrated-source':
        raise ValueError('Expected the integrated protocol source distribution')
    relative = Path(origin['path'])
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError('Protocol source path must remain inside RS-fMRI')
    protocol = root / 'support' / relative
    if protocol.is_symlink() or not protocol.is_dir():
        raise ValueError('Integrated protocol source directory is missing or redirected')
    layout = json.loads((root / 'support/config/stage-paths.json').read_text())
    aliases = json.loads((root / 'support/config/legacy-paths.json').read_text())
    directories, flattened, canonical = source_layout(root, protocol, layout, aliases)
    scope = [str(path.relative_to(repository)) for path in (*directories, *sorted(flattened))]
    # The folder index is separate from the historical source QC guide in docs/.
    index = root / '01-selection/code/source_qc/README.md'
    scope.append(':(exclude,literal)' + index.relative_to(repository).as_posix())
    # The local study launcher and batch examples now share a directory with
    # the imported session runner. They have never belonged to its source record.
    session = root / '04-preprocessing/code/sessionwise_preprocessing'
    for name in ('03_01_imaging.py', 'local_batch.example.json', 'local_batch.seeded.example.json'):
        scope.append(':(exclude)' + (session / name).relative_to(repository).as_posix())
    rows = _git(repository, 'ls-files', '--stage', '-z', '--', *scope).split(b'\0')
    entries = {}
    optional_sources = {}
    for row in rows:
        if not row:
            continue
        fields, path = row.split(b'\t', 1)
        mode, blob, stage = fields.decode().split()
        if mode == '160000':
            previous = root / layout['s11_atlas_bold']
            atlas = previous.parent / 'code' / previous.name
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
    for path in flattened:
        if path.relative_to(repository).as_posix() not in entries:
            raise ValueError(f'Mapped protocol file is missing from the index: {path}')
    # Compare with HEAD as well as the index: staging an edit must not make an
    # uncommitted runner eligible for a deployment receipt.
    controls = [root / 'support/config' / name for name in ('legacy-paths.json', 'stage-paths.json')]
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
        local_name = canonical.get(path)
        if local_name is None:
            method = next(key for key in directories if path.is_relative_to(key))
            local_name = directories[method] + path.relative_to(method).as_posix()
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
    """Locate the numbered QC scripts used by the integrated XCP-D runner."""
    scripts = {
        'summarize_motion_from_confounds': '06_02_summarize_motion_from_confounds.py',
        'extract_euler_from_freesurfer': '06_03_extract_euler_from_freesurfer.py',
        'finalize_inclusion': '06_04_finalize_inclusion.py',
    }
    return Path(protocol).parents[1] / '07-quality-control/code' / scripts[name]
