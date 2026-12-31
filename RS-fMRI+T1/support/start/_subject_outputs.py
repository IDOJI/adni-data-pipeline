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
            saved = read_json(manifest)
            # A sealed record from before software capture must remain readable and byte-identical.
            if not any('software' in row for row in saved['sessions']):
                for row in record['sessions']:
                    row.pop('software', None)
            require(saved == record, f'Participant record changed: {manifest}')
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


def _software(execution, version):
    """Keep only portable evidence, without the command, mounts, license or host paths."""
    image = execution.get('image', {})
    digest = image.get('resolved', '').partition('@sha256:')[2]
    details = dict(tag=image.get('tag'), sha256=digest or None, image_id=image.get('image_id'))
    if 'tags' in image:
        details['tags'] = image['tags']
    docker = execution.get('docker', {})
    return dict(version=version, image=details, docker={k: docker.get(k) for k in ('desktop', 'engine', 'cli')})


def _generated_version(path, tool):
    if not path.is_file():
        return None
    versions = {g.get('Version') for g in read_json(path).get('GeneratedBy', [])
                if g.get('Name', '').lower().replace('_', '-') == tool}
    require(len(versions) <= 1, f'Conflicting {tool} versions in {path}')
    return next(iter(versions), None)


def _preprocessing_software(case, pair):
    software = {}
    for tool in ('fmriprep', 'mriqc'):
        proof = case['executions'][tool]
        path = Path(proof['record'])
        require(resident_sha(path) == proof['sha256'], f'Changed {tool} execution record: {path}')
        execution = read_json(path)
        version = _generated_version(pair / tool / 'dataset_description.json', tool)
        if tool == 'mriqc':
            versions = {read_json(p).get('provenance', {}).get('version')
                        for p in (pair / tool).glob('sub-*/**/func/*_bold.json')}
            versions.discard(None)
            require(len(versions) <= 1 and (not version or not versions or version in versions),
                    f'Conflicting MRIQC versions in {pair}')
            version = next(iter(versions), version)
        software[tool] = _software(execution, version)
    stem = f"sub-{case['subject']}_ses-{case['session']}"
    stamp = pair / 'fmriprep/sourcedata/freesurfer' / stem / 'scripts/build-stamp.txt'
    build = stamp.read_text().strip() if stamp.is_file() else None
    match = re.search(r'-(\d+\.\d+\.\d+)(?:-|$)', build or '')
    software['freesurfer'] = dict(software['fmriprep'], version=match.group(1) if match else None,
                                  build_stamp=build, bundled_in='fmriprep')
    return software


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
            if 'executions' in case:
                row['software'] = _preprocessing_software(case, pair)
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


def _input_software(app, ptid, session):
    """Use the verified Step 4B session, including its original launch environment."""
    if not app.cfg.get('preprocessing_root'):
        return {}
    root = public_output(Path(app.cfg['preprocessing_root']))
    path = subject_path(root / ptid, 'Step04B')
    if not path.is_file():
        return {}
    record = read_json(path)
    matches = [row for row in record['sessions'] if row['session'] == session and row['status'] == 'published']
    require(record['subject'] == ptid and len(matches) == 1, 'Inconsistent Step 4B software evidence.')
    return matches[0].get('software', {})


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
        inputs = _input_software(app, ptid, name)
        for item in ('archive_ready.json', 'pre_qc.json'):
            files[ptid][base + item] = stage / item, resident_sha(stage / item)
        for row in rows:
            run = run_key(row)
            require(row['sub'] == 'sub-' + subject and row['ses'] == 'ses-' + name
                    and re.fullmatch(r'[A-Za-z0-9_-]+', run), 'XCP-D participant or session mismatch.')
            result = dict(session=name, run=run, status=row['xcpd_status'],
                          epi_image_id=row['epi_image_id'], t1_image_id=row['mt1_image_id'])
            sessions[ptid].append(result)
            software = dict(inputs)
            for tool in ('fmriprep', 'mriqc', 'freesurfer'):
                value = row.get(tool + '_version')
                if tool not in software and value and value != 'NA':
                    software[tool] = _software({}, value)
            if row['xcpd_status'] in ('success', 'skipped_insufficient_time') and row.get('xcpd_attempt'):
                attempt = Path(row['xcpd_attempt'])
                receipt = attempt / 'execution.json'
                if receipt.is_file():
                    execution = read_json(receipt)
                    version = row.get('xcpd_version') or _generated_version(
                        attempt / 'derivatives/dataset_description.json', 'xcp-d')
                    software['xcpd'] = _software(execution, version)
            if software:
                result['software'] = software
            if row['xcpd_status'] == 'success':
                attempt = Path(row['xcpd_attempt'])
                for rel, digest in read_json(attempt / 'output_manifest.json').items():
                    path = attempt / 'derivatives' / checked(rel)
                    files[ptid][base + f'runs/{run}/xcp_d/{rel}'] = path, digest
    options = {k: app.cfg[k] for k in ('xcpd_version', 'random_seed', 'atlases') if k in app.cfg}
    _publish(folder, sessions, files, options, persist=persist)
