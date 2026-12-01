"""Create local links for the earlier RS-fMRI command paths."""
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile


def reuse_atlas_cache(root: Path) -> None:
    stage = root / '04-postprocessing'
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


def setup(root: Path) -> int:
    config = root / 'support/config'
    links = json.loads((config / 'legacy-paths.json').read_text())
    stages = json.loads((config / 'stage-paths.json').read_text())
    links.update({f'support/pipeline/{old}': new for old, new in stages.items()})

    # Historical method directories may contain only generated file links.
    # Create their real directories before validating any directory aliases.
    parents = {parent for name in links for parent in Path(name).parents if parent != Path('.')}
    for parent in sorted(parents, key=lambda path: (len(path.parts), path)):
        directory = root / parent
        if parent.is_absolute() or '..' in parent.parts or directory.resolve() != directory:
            raise ValueError(f'Compatibility directory is redirected: {directory}')
        directory.mkdir(exist_ok=True)

    pending = []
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
            previous = Path(os.path.normpath(link.parent / link.readlink()))
            seen = set()
            while previous != target:
                if previous in seen or not previous.is_relative_to(root):
                    raise ValueError(f'Unexpected compatibility link: {link}')
                seen.add(previous)
                relative = previous.relative_to(root)
                ancestor = next((p for p in (relative, *relative.parents) if str(p) in links), None)
                if ancestor is None:
                    raise ValueError(f'Unexpected compatibility link: {link}')
                previous = root / links[str(ancestor)] / relative.relative_to(ancestor)
            continue
        if link.exists() or link.is_symlink():
            raise ValueError(f'Move the existing path before setting up compatibility: {link}')
        pending.append((link, target))

    for link, target in pending:
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(os.path.relpath(target, link.parent))
    reuse_atlas_cache(root)
    return len(pending)


def main():
    try:
        count = setup(Path(__file__).resolve().parents[1])
    except (OSError, ValueError) as error:
        sys.exit(f'RS-fMRI setup: {error}')
    print(f'RS-fMRI command paths ready ({count} links created).')


if __name__ == '__main__':
    main()
