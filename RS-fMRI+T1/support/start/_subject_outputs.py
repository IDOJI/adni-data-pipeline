"""Publish verified session files under the participant who owns them."""
from collections import defaultdict
from pathlib import Path
import re
import shutil
from tempfile import NamedTemporaryFile

from support.pipeline._participant_metadata import subject_path
from support.pipeline._shared import read_json, resident_sha
from support.start._step_paths import public_output
from support.start._study import settings
from support.workflow._archive_files import PTID, checked, distinct, require


def participant(root, ptid):
    require(PTID.fullmatch(ptid), f'Invalid participant ID: {ptid}')
    path = root / ptid
    require(path.resolve() == path and (not path.exists() or path.is_dir()),
            f'Invalid or redirected participant folder: {path}')
    return path


def _children(path):
    return [p for p in path.iterdir() if p.name != '.DS_Store' and not p.name.startswith('._')]


def _inventory(root, subjects):
    require(root.resolve() == root and root.is_dir() and {p.name for p in _children(root)} == set(subjects),
            f'Participant folders differ from the verified inventory: {root}')


def _verify_files(folder, record, manifest):
    expected = record['files_sha256']
    folders = {parent for key in expected for parent in (folder / key).parents if parent.is_relative_to(folder)}
    actual = set()
    pending = [folder]
    while pending:
        for item in _children(pending.pop()):
            require(not item.is_symlink(), f'Redirected participant output: {item}')
            if item == folder / '.execution' and item.is_dir():
                continue
            if item.is_dir():
                require(item in folders, f'Unexpected participant directory: {item}')
                pending.append(item)
            elif item != manifest:
                name = item.relative_to(folder).as_posix()
                require(name in expected and resident_sha(item) == expected[name],
                        f'Participant output changed: {item}')
                actual.add(name)
    require(actual == expected.keys(), f'Missing participant output in {folder}')


def verified_subjects(folder):
    """Check public files before a later step reads the private execution records."""
    root = public_output(folder)
    if root == folder:
        return {}
    path = folder / 'subjects.json'
    require(not path.is_symlink() and path.is_file(), f'Complete the participant publication in {root}.')
    subjects = read_json(path)
    if folder.parent.name == '.execution':
        require(set(subjects) == {folder.parents[1].name}, 'Participant inventory mismatch.')
    else:
        _inventory(root, subjects)
    for ptid, expected in subjects.items():
        target = participant(root, ptid)
        manifest = subject_path(target, folder.name)
        require(not manifest.is_symlink() and resident_sha(manifest) == expected,
                f'Participant record changed: {manifest}')
        record = read_json(manifest)
        require(record['subject'] == ptid and record['step'] == folder.name,
                f'Participant record identity mismatch: {target}')
        for name, digest in record.get('execution_sha256', {}).items():
            require(resident_sha(folder / checked(name)) == digest, 'Participant execution record changed.')
        _verify_files(target, record, manifest)
    return subjects


def _install(source, path):
    """Publish a private copy so edits cannot change execution records."""
    require(not path.is_symlink() and path.resolve() == path, f'Redirected participant output: {path}')
    if path.exists():
        return
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        pending = Path(temp.name)
    try:
        shutil.copyfile(source, pending)
        require(not path.exists() and not path.is_symlink(), f'Output already exists: {path}')
        pending.rename(path)
    finally:
        pending.unlink(missing_ok=True)


def _publish(folder, sessions, files, options, *, persist):
    root = public_output(folder)
    frozen = (folder / 'subjects.json').exists()
    scoped = folder.parent.name == '.execution'
    if scoped:
        require(set(sessions) == {folder.parents[1].name}, 'Participant inventory mismatch.')
    elif frozen or not persist:
        _inventory(root, sessions)
    subjects = {}
    for ptid, rows in sorted(sessions.items()):
        target = participant(root, ptid)
        sources = files[ptid]
        manifest = subject_path(target, folder.name)
        distinct([*sources, manifest.name])
        record = dict(version=1, subject=ptid, step=folder.name, settings=options, sessions=rows,
                      files_sha256={name: value for name, (_, value) in sources.items()})
        if scoped:
            record.update(status='complete', execution_sha256={
                name: resident_sha(folder / name) for name in
                ('cohort.json', 'step3-inputs.json', 'preprocessing.yaml', 'verified-inputs.json', 'xcpd.json')
                if (folder / name).is_file()})
        require(not manifest.is_symlink(), f'Redirected participant record: {manifest}')
        if persist and not frozen and not manifest.exists():
            target.mkdir(mode=0o700, parents=True, exist_ok=True)
            for name, (source, _) in sources.items():
                _install(source, target / checked(name))
            _verify_files(target, record, manifest)
            settings(manifest, record)
        else:
            require(read_json(manifest) == record, f'Participant record changed: {manifest}')
            _verify_files(target, record, manifest)
        subjects[ptid] = resident_sha(manifest)
    if not scoped:
        _inventory(root, subjects)
    path = folder / 'subjects.json'
    require(not path.is_symlink(), f'Redirected participant inventory: {path}')
    if persist and not frozen:
        settings(path, subjects)
    else:
        require(read_json(path) == subjects, f'Participant inventory changed: {path}')


def _pair_identity(pair):
    meta = read_json(pair / 'pair_metadata.json')
    ptid = pair.parent.name
    subject, session = meta.get('subject'), meta.get('execution_session_label')
    label = ptid.replace('_', '')
    require(meta.get('ptid') == ptid and meta.get('pair_id') == pair.name and subject in (label, 'ADNI' + label)
            and isinstance(session, str) and re.fullmatch(r'[A-Za-z0-9_-]+', session),
            'Invalid published pair identity.')
    if pair.name.startswith('EPII'):
        require(pair.name == session == f"EPII{meta['epi_image_id']}T1I{meta['mt1_image_id']}",
                'Published Image ID session mismatch.')
    return subject, session


def preprocessing(folder, handoff, prep, *, persist):
    if public_output(folder) == folder:
        return
    from support.pipeline._preprocessing_inputs import MANIFEST, image_records

    sessions, files = defaultdict(list), defaultdict(dict)
    for case in [*handoff['acquisitions'], *handoff.get('skipped', [])]:
        ptid, name = case['ptid'], case['session']
        require(re.fullmatch(r'[A-Za-z0-9_-]+', name), 'Invalid preprocessing session.')
        row = {k: case[k] for k in ('session', 'epi_image_id', 't1_image_id', 'sdc', 'reason') if k in case}
        row['status'] = case.get('status', 'skipped')
        sessions[ptid].append(row)
        if row['status'] == 'published':
            pair = Path(case['pair'])
            require(pair.parent.name == ptid, 'Preprocessing participant mismatch.')
            require(_pair_identity(pair) == (case['subject'], name), 'Preprocessing session mismatch.')
            for rel, digest in {**case['artifacts_sha256'], 'pair_metadata.json': case['metadata_sha256']}.items():
                files[ptid][f'sessions/{name}/{checked(rel)}'] = pair / rel, digest
    if (folder / MANIFEST).is_file():
        record = read_json(folder / MANIFEST)
        for name, path in image_records(folder, record).items():
            ptid = read_json(path)['ptid']
            require(ptid in sessions, 'Image decision outside the preprocessing selection.')
            files[ptid]['images/' + name] = path, record['image_records'][name]
    options = {k: prep[k] for k in ('images', 'random_seed', 'output_spaces', 'epi_correction',
                                   'slice_timing_correction') if k in prep}
    _publish(folder, sessions, files, options, persist=persist)


def postprocessing(folder, app, results, *, persist):
    if public_output(folder) == folder:
        return
    from support.pipeline._xcpd_contract import run_key

    sessions, files = defaultdict(list), defaultdict(dict)
    for pair, rows in results:
        ptid = pair.parent.name
        subject, name = _pair_identity(pair)
        base = f'sessions/{name}/'
        stage = app.stage_dir(pair)
        for item in ('archive_ready.json', 'pre_qc.json'):
            files[ptid][base + item] = stage / item, resident_sha(stage / item)
        for row in rows:
            run = run_key(row)
            require(row['sub'] == 'sub-' + subject and row['ses'] == 'ses-' + name
                    and re.fullmatch(r'[A-Za-z0-9_-]+', run), 'XCP-D participant or session mismatch.')
            sessions[ptid].append(dict(session=name, run=run, status=row['xcpd_status'],
                                       epi_image_id=row['epi_image_id'], t1_image_id=row['mt1_image_id']))
            if row['xcpd_status'] == 'success':
                attempt = Path(row['xcpd_attempt'])
                for rel, digest in read_json(attempt / 'output_manifest.json').items():
                    path = attempt / 'derivatives' / checked(rel)
                    files[ptid][base + f'runs/{run}/xcp_d/{rel}'] = path, digest
    options = {k: app.cfg[k] for k in ('xcpd_version', 'random_seed', 'atlases') if k in app.cfg}
    _publish(folder, sessions, files, options, persist=persist)
