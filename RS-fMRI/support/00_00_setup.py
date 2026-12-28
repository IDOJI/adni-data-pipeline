"""Create local links for the earlier RS-fMRI command paths."""
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory

STAGE_RELOCATIONS = {
    '02-bids': '03-bids',
    '03-preprocessing': '04-preprocessing',
    '04-postprocessing': '05-postprocessing',
    '05-export': '06-export',
    '06-quality-control': '07-quality-control',
    '07-harmonization': '08-harmonization',
}

RETIRED_SCRIPT_NUMBERS = {
    '03-bids': {'02_01', '02_02', '02_04'},
    '04-preprocessing': {f'03_{n:02d}' for n in range(7, 16)},
    '07-quality-control': {f'06_{n:02d}' for n in (2, 3, 4, 5, 8, 9, 10)},
}


def relocated_path(root, path):
    if not path.is_relative_to(root) or path == root:
        return path
    stage, *tail = path.relative_to(root).parts
    return root.joinpath(STAGE_RELOCATIONS.get(stage, stage), *tail)


def retired_path(root, relative):
    """Return the former source-folder path for an existing code path."""
    parts = relative.parts
    if relative.is_relative_to('03-bids/code/post_clinica_qc'):
        return root.joinpath(*parts[:2], 'statmind', *parts[2:])
    if len(parts) < 3 or parts[1] != 'code' or relative.name[:5] not in RETIRED_SCRIPT_NUMBERS.get(parts[0], ()):
        return None
    parents = {Path(parts[0], 'code')}
    if parts[0] == '04-preprocessing':
        parents.update({Path(parts[0], 'code/slurm'), Path(parts[0], 'code/diagnostics')})
    if relative.parent in parents:
        return root.joinpath(*parts[:2], 'statmind', relative.name)


def retire_package_aliases(root, links):
    """Remove previously generated import aliases, preserving other local files."""
    package = Path('03-bids/code/post_clinica_qc')
    directories = {root / stage / 'code/statmind' for stage in RETIRED_SCRIPT_NUMBERS}
    for old, new in links.items():
        alias, target = Path(old), Path(new)
        if not alias.is_relative_to(package) or target.parent != alias.parent:
            continue
        previous = retired_path(root, alias)
        if previous.parent.resolve() != previous.parent:
            continue
        if previous.is_symlink() and previous.readlink() == Path(target.name):
            previous.unlink()
        parent = previous.parent
        while parent.name != 'statmind':
            directories.add(parent)
            parent = parent.parent
    for directory in sorted(directories, key=lambda d: len(d.parts), reverse=True):
        if directory.resolve() != directory or not directory.is_dir():
            continue
        try:
            directory.rmdir()
        except OSError as error:
            if error.errno not in (errno.ENOTEMPTY, errno.EEXIST):
                raise


def reuse_atlas_cache(root: Path) -> None:
    stage = root / '05-postprocessing'
    previous = stage / 'atlas_bold'
    current = stage / 'code/atlas_bold'
    cache = Path('02_atlases/templateflow')
    if not (previous / cache).is_dir():
        return

    manifest = json.loads((current / 'templateflow_payloads.json').read_text())
    for payload in manifest['payloads']:
        relative = Path(payload['cache_path'])
        if not relative.is_relative_to(cache) or '..' in relative.parts:
            raise ValueError(f'Invalid TemplateFlow cache path: {relative}')
        source, target = previous / relative, current / relative
        if (target.exists() or target.is_symlink() or target.parent.resolve() != target.parent
                or source.resolve() != source or not source.is_file()):
            continue
        size = payload['size']
        with source.open('rb') as stream:
            data = stream.read(size + 1)
        if len(data) != size or hashlib.sha256(data).hexdigest() != payload['sha256']:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=target.parent) as temp:
            temp.write(data)
            temp.flush()
            try:
                os.link(temp.name, target)
            except FileExistsError:
                pass


def setup(root: Path, *, bids_only=False) -> int:
    config = root / 'support/config'
    # Concurrent study commands share the same checkout and generated links.
    with (config / 'legacy-paths.json').open() as manifest:
        fcntl.flock(manifest, fcntl.LOCK_EX)
        links = json.load(manifest)
        stages = json.loads((config / 'stage-paths.json').read_text())
        if bids_only:
            # The BIDS entry point imports selection, conversion and shared utilities.
            prefixes = ('01-selection/', '03-bids/', 'support/pipeline/')
            links = {name: target for name, target in links.items()
                     if name == 'pipeline' or (name.startswith(prefixes) and name.endswith('.py'))}
            packages = {str(Path(name).parent) for name in links}
            stages = {name: target for name, target in stages.items() if target in packages}
        links.update({f'support/pipeline/{old}': new for old, new in stages.items()})
        count = install_links(root, links)
        if not bids_only:
            retire_package_aliases(root, links)
            reuse_atlas_cache(root)
        return count


def install_links(root: Path, links: dict) -> int:
    # Historical method directories may contain only generated file links.
    # Create their real directories before validating any directory aliases.
    parents = {parent for name in links for parent in Path(name).parents if parent != Path('.')}
    for parent in sorted(parents, key=lambda path: (len(path.parts), path)):
        directory = root / parent
        if parent.is_absolute() or '..' in parent.parts or directory.resolve() != directory:
            raise ValueError(f'Compatibility directory is redirected: {directory}')
        directory.mkdir(exist_ok=True)

    pending = []
    replacements = []
    for legacy, current in links.items():
        link, target = root / legacy, root / current
        if (link.parent.resolve() != link.parent or not link.parent.is_relative_to(root)
                or target.resolve() != target or not target.is_relative_to(root) or not target.exists()):
            raise ValueError(f'Invalid compatibility path: {legacy} → {current}')
        if link.is_symlink():
            if link.resolve() == target:
                continue
            # Previously installed aliases can still name a path which this run
            # will create, e.g. start/01_select.py -> 01-selection/run.py.
            old_target = link.readlink()
            previous = Path(os.path.normpath(link.parent / old_target))
            # Older receipts fingerprint the numbered verifier. Only move its
            # two generated import aliases; the verifier itself stays in place.
            migrated = relocated_path(root, previous)
            if migrated != previous and migrated == target:
                replacements.append((link, target, old_target))
                continue
            if (relocated_path(root, link) in (root / '03-bids/bids_identity/binding.py',
                                               root / '03-bids/code/bids_identity/binding.py')
                    and migrated in (root / '03-bids/code/bids_identity/02_20_bind_images.py',
                                     root / '03-bids/bids_identity/02_20_bind_images.py')
                    and links.get(str(migrated.relative_to(root)), str(migrated.relative_to(root)))
                    == '03-bids/code/bids_identity/02_20_bind_images.py'):
                replacements.append((link, target, old_target))
                continue
            if migrated == retired_path(root, Path(current)):
                if previous.parent.resolve() != previous.parent or previous.exists() or previous.is_symlink():
                    raise ValueError(f'Unexpected compatibility link: {link}')
                replacements.append((link, target, old_target))
                continue
            seen = set()
            moved = False
            while previous != target:
                if previous in seen or not previous.is_relative_to(root):
                    raise ValueError(f'Unexpected compatibility link: {link}')
                seen.add(previous)
                relative = previous.relative_to(root)
                ancestor = next((p for p in (relative, *relative.parents) if str(p) in links), None)
                if ancestor is None:
                    destination = relocated_path(root, previous)
                    if destination == previous:
                        raise ValueError(f'Unexpected compatibility link: {link}')
                    previous = destination
                    moved = True
                else:
                    previous = root / links[str(ancestor)] / relative.relative_to(ancestor)
            if moved:
                replacements.append((link, target, old_target))
            continue
        if link.exists() or link.is_symlink():
            raise ValueError(f'Move the existing path before setting up compatibility: {link}')
        pending.append((link, target))

    for link, target, old_target in replacements:
        if not link.is_symlink() or link.readlink() != old_target:
            raise ValueError(f'Compatibility link changed during setup: {link}')
        with TemporaryDirectory(dir=link.parent) as directory:
            replacement = Path(directory) / 'link'
            replacement.symlink_to(os.path.relpath(target, link.parent))
            replacement.replace(link)
    for link, target in pending:
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(os.path.relpath(target, link.parent))
    return len(pending) + len(replacements)


def main():
    try:
        count = setup(Path(__file__).resolve().parents[1])
    except (OSError, ValueError) as error:
        sys.exit(f'RS-fMRI setup: {error}')
    print(f'RS-fMRI command paths ready ({count} links created or updated).')


if __name__ == '__main__':
    main()
