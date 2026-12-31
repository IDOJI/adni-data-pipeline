"""Publish a complete cohort derivative dataset from verified per-session tool outputs."""
import hashlib
from html import escape
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

from ._step_paths import derivative_root
from ._study import settings
from support.pipeline._shared import sha


def _file_hash(data):
    return hashlib.sha256(data).hexdigest()


def _description_identity(source):
    data = json.loads(source.read_text())
    return (data.get('DatasetType'), data.get('BIDSVersion'), data.get('Name'),
            [(item.get('Name'), item.get('Version')) for item in data.get('GeneratedBy', [])])


def report_index(sub, sessions):
    """Build the same participant index for a published study and a restored cohort."""
    items = [f'<li><a href="logs/reports/{sub}/{ses}/{sub}.html">{escape(ses)}</a></li>' for ses in sorted(sessions)]
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><title>{sub} reports</title>'
            f'<h1>{sub}</h1><ul>{"".join(items)}</ul></html>\n').encode()


def _layout(sources):
    files, links, reports = {}, {}, {}
    for sub, ses, root, hashes in sorted(sources, key=lambda item: item[:2]):
        if not re.fullmatch(r'sub-\d{3}S\d{4,}', sub) or not re.fullmatch(r'ses-EPII\d+T1I\d+', ses):
            raise ValueError('Invalid image-pair derivative identity')
        sessions = reports.setdefault(sub, [])
        if ses in sessions or sub + '.html' not in hashes or 'dataset_description.json' not in hashes:
            raise ValueError(f'Duplicate session or incomplete derivative dataset for {sub} {ses}')
        sessions.append(ses)
        mirror = Path('logs/reports') / sub / ses
        for name, digest in sorted(hashes.items()):
            rel = Path(name)
            if rel.is_absolute() or '..' in rel.parts or not rel.parts or rel.is_relative_to('logs/reports'):
                raise ValueError(f'Invalid derivative file path: {name}')
            if rel.parts[0].startswith('sub-') and len(rel.parts) > 1:
                if rel.parts[0] != sub or (rel.parts[1].startswith('ses-') and rel.parts[1] != ses):
                    raise ValueError(f'Derivative belongs to a different subject or session: {name}')
            source = root / rel
            entry = (source, digest)
            # The original HTML and its entire relative-path context remain available.
            # Large trees that are already session-specific or shared unchanged are linked once.
            subtree = next((p for p in (Path(sub) / ses, Path('sourcedata'), Path('atlases'))
                            if rel.is_relative_to(p) and rel != p), None)
            if subtree:
                link = mirror / subtree
                links[link] = os.path.relpath(subtree, start=link.parent)
            else:
                files[mirror / rel] = entry
            if name == sub + '.html':
                continue
            prior = files.get(rel)
            if prior and prior[1] != digest:
                # Each source's logs, report assets, and top-level HTML have a session-specific copy.
                if rel.parts[0] == 'logs' or 'figures' in rel.parts or rel.suffix == '.html':
                    continue
                if name == 'dataset_description.json' and _description_identity(prior[0]) == _description_identity(source):
                    continue
                raise ValueError(f'Conflicting shared derivative file: {name}')
            files[rel] = entry
        for path in root.rglob('*'):
            if not path.is_symlink() or path.is_file() or path.name.startswith('._'):
                continue
            relative = path.relative_to(root)
            resolved = path.resolve()
            if not resolved.is_relative_to(root.resolve()) or not resolved.is_dir():
                raise ValueError(f'Unresolved or external derivative directory link: {relative}')
            destination = resolved.relative_to(root.resolve())
            if relative.is_relative_to(destination):
                raise ValueError(f'Cyclic derivative directory link: {relative}')
            value = os.path.relpath(destination, start=relative.parent)
            if relative in links and links[relative] != value:
                raise ValueError(f'Conflicting derivative directory link: {relative}')
            links[relative] = value
            if not any(relative.is_relative_to(p) for p in (Path(sub) / ses, Path('sourcedata'), Path('atlases'))):
                links[mirror / relative] = value
    for sub, sessions in reports.items():
        document = report_index(sub, sessions)
        files[Path(sub + '.html')] = document, _file_hash(document)
    return files, links


def _verify(root, expected, links):
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f'Invalid derivative root: {root}')
    actual_files, actual_links, cache = {}, {}, {}
    for path in root.rglob('*'):
        relative = path.relative_to(root).as_posix()
        if path.name == '.DS_Store' or path.name.startswith('._'):
            continue
        if path.is_symlink():
            if not path.is_dir():
                raise ValueError(f'Unresolved derivative directory link: {relative}')
            actual_links[relative] = os.readlink(path)
        elif path.is_file():
            stat = path.stat()
            inode = (stat.st_dev, stat.st_ino)
            if inode not in cache:
                cache[inode] = sha(path)
            actual_files[relative] = cache[inode]
    if actual_files != expected or actual_links != links:
        raise ValueError(f'Derivative files differ from verified session outputs: {root}')


def publish(study, stage, sources, *, persist=True, dataset_links=None, folder=None):
    """Install the frozen cohort as one directory and verify it before issuing its receipt."""
    folder = folder or study / '03-imaging'
    target = derivative_root(folder) / stage
    receipt = folder / (stage + '-publication.json')
    if target.parent.is_symlink() or target.is_symlink():
        raise ValueError(f'Redirected managed derivative destination: {target}')
    if not sources:
        raise ValueError('A derivative dataset requires at least one successful session')
    files, links = _layout(sources)
    description = Path('dataset_description.json')
    descriptor = json.loads(files[description][0].read_text())
    generators = descriptor.get('GeneratedBy', [])
    other_generators = [json.loads((root / description).read_text()).get('GeneratedBy', [])
                        for _, _, root, _ in sources]
    shared = [{key: value for key, value in generator.items()
               if all(key in group[i] and group[i][key] == value for group in other_generators)}
              for i, generator in enumerate(generators)]
    if shared != generators:
        # XCP-D records its per-run ConfigurationHash here; native reports retain it.
        descriptor['GeneratedBy'] = shared
    for name, source in (dataset_links or {}).items():
        pointers = descriptor.get('DatasetLinks', {})
        if name not in pointers or (name == 'templateflow' and not str(pointers[name]).startswith('/')):
            continue
        if name == 'templateflow' and source is None:
            # The image's cache has no path in the published study.
            del pointers[name]
        else:
            pointers[name] = os.path.relpath(source, target)
    if dataset_links or shared != generators:
        content = (json.dumps(descriptor, indent=2) + '\n').encode()
        files[description] = content, _file_hash(content)
    expected = {p.as_posix(): digest for p, (_, digest) in files.items()}
    pointers = {p.as_posix(): value for p, value in links.items()}
    proof = dict(schema=1, root=str(target), files_sha256=expected, relative_links=pointers)
    if receipt.exists() and json.loads(receipt.read_text()) != proof:
        raise ValueError(f'Derivative publication receipt has changed: {receipt}')
    if target.exists():
        _verify(target, expected, pointers)
    elif receipt.exists():
        raise ValueError(f'Missing published derivative dataset: {target}')
    elif persist:
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.' + stage + '-', dir=target.parent) as tmp:
            staging = Path(tmp) / stage
            staging.mkdir()
            copied = {}
            for rel, (source, digest) in files.items():
                dst = staging / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                if source in copied:
                    try:
                        os.link(copied[source], dst)
                    except OSError:
                        shutil.copyfile(copied[source], dst)
                elif isinstance(source, bytes):
                    dst.write_bytes(source)
                else:
                    shutil.copyfile(source, dst)
                copied[source] = dst
            for rel, value in links.items():
                dst = staging / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                (dst.parent / value).resolve().mkdir(parents=True, exist_ok=True)
                dst.symlink_to(value, target_is_directory=True)
            _verify(staging, expected, pointers)
            staging.rename(target)
    if persist:
        settings(receipt, proof)
    return target


def raw_reference(folder, plans, *, persist):
    """Resolve bids:raw URIs for paired BIDS and imported external acquisitions."""
    roots, canonical = set(), True
    links = {}
    for plan in plans:
        sub = 'sub-' + plan['subject']
        ses = 'ses-' + plan['session']
        relative = Path(sub) / ses
        runtime = folder / 'cases' / ('I' + plan['epi_image_id']) / 'pair/processing/bids' / relative
        expected = {}
        for role, directory, suffix in [('epi', 'func', 'task-rest_bold'), ('t1', 'anat', 'T1w')]:
            scan = plan[role]
            root = Path(scan['BIDS_ROOT'])
            roots.add(root)
            for ext, field in [('.nii.gz', 'NIFTI'), ('.json', 'JSON')]:
                name = Path(directory) / f'{sub}_{ses}_{suffix}{ext}'
                expected[name] = scan[field + '_SHA256']
                if Path(scan['BIDS_' + field + '_PATH']) != root / relative / name:
                    canonical = False
        links[relative] = runtime, expected
    if canonical and len(roots) == 1 and folder.parent.name != '.execution':
        return roots.pop()
    target = folder / 'raw-reference'
    for runtime, expected in links.values():
        actual = {p.relative_to(runtime): sha(p) for p in runtime.glob('*/*') if p.is_file()}
        if actual != expected:
            raise ValueError('Isolated raw inputs differ from the verified EPI and T1')
    descriptor = b'{"Name":"Verified image-pair source reference","BIDSVersion":"1.10.0","DatasetType":"raw"}\n'
    pointers = {p.as_posix(): os.path.relpath(runtime, target / p.parent) for p, (runtime, _) in links.items()}
    evidence = {'dataset_description.json': _file_hash(descriptor)}
    if target.exists() or target.is_symlink():
        _verify(target, evidence, pointers)
    elif persist:
        with tempfile.TemporaryDirectory(prefix='.raw-reference-', dir=folder) as tmp:
            staging = Path(tmp) / 'raw-reference'
            staging.mkdir()
            (staging / 'dataset_description.json').write_bytes(descriptor)
            for name, value in pointers.items():
                link = staging / name
                link.parent.mkdir(exist_ok=True)
                link.symlink_to(value, target_is_directory=True)
            staging.rename(target)
        _verify(target, evidence, pointers)
    return target
