"""Discover private studies and split their portable files by participant."""
from pathlib import Path
from contextlib import ExitStack
import fcntl
import json
import os
import re

from support.workflow._archive_batch import add_profiles, load_mapping, record_versions
from support.workflow._archive_files import Bundle, PTID, SHARED, SUBJECT_FORMAT, checked, destination, digest, require
from support.pipeline._shared import archiving_step3, read, write
from support.pipeline._participant_metadata import VERIFICATION, mapping_path, read_participant, step3_subject, subject_filename, subject_path
from support.pipeline import _scan_contract as _selection_identity
from support.start._step_paths import (derivative_root, postprocessing_pair, processing_path, processing_subject,
                                       processing_subjects, public_output, step_path, study_folders)
from support.start._study import STEP2_DIRS, STEP3_DIRS, bids_state_dir, read_handoff, study_bids

OPTIONAL_BIDS_FILES = ('participants.tsv', 'task-rest_bold.json')
MAPPING_FIELDS = _selection_identity.MAPPING_FIELDS
image_id = _selection_identity.image_id
pair_session_id = _selection_identity.pair_session_id
scan_date = _selection_identity.scan_date


def ptid(label):
    if PTID.fullmatch(label):
        return label
    match = re.fullmatch(r'(?:sub-)?(?:ADNI)?(\d{3})S(\d{4,})', label)
    require(match, f'Unsupported ADNI participant: {label}')
    return '_S_'.join(match.groups())


def load(path, default=None):
    return json.loads(path.read_text()) if path.is_file() else default


def directories(path):
    return sorted(p for p in path.iterdir() if p.is_dir() and not p.name.startswith('.')) if path.is_dir() else []


def tree(bundle, source, prefix, *, skip=(), include_work=False, allowed=None):
    """Materialize local links only. A relocated external tree requires explicit restoration first."""
    if not source.exists() and not source.is_symlink():
        return
    allowed = allowed or source.resolve()
    def visit(path, name, ancestors):
        real = path.resolve(strict=True)
        require(real.is_relative_to(allowed), f'External link in archive input: {path}')
        if bundle.meta['subject'] != SHARED:
            # Legacy runtime trees can contain a cohort table even for one subject.
            if 'participants.tsv' in (name.name.casefold(), real.name.casefold()):
                return
            for rel in (name.as_posix(), real.relative_to(allowed).as_posix()):
                require(owner(rel) in (None, bundle.meta['subject']), f'Participant mismatch in archive path: {rel}')
        if real.is_file():
            bundle.add(name, real)
            return
        require(real.is_dir() and real not in ancestors, f'Unsupported or cyclic entry: {path}')
        for child in sorted(real.iterdir()):
            if (child.name in skip or child.name in ('templateflow', 'license.txt', '.DS_Store', '.git')
                    or child.name.startswith('._') or child.name.endswith('.lock')
                    or (child.name == 'work' and not include_work)):
                continue
            visit(child, name / child.name, ancestors | {real})
    visit(source, Path(prefix), set())


def check_pair(row, subject, sub):
    require(row['subject_id'] == subject and row['bids_subject_id'] == sub and ptid(sub) == subject,
            'Mapping participant conflict.')
    epi, t1 = (image_id(row[k]) for k in ('epi_image_id', 't1_image_id'))
    ses = row['bids_session_id']
    require(epi != t1 and re.fullmatch(r'ses-[a-zA-Z0-9]+', ses), 'Invalid pair identity.')
    if ses.startswith('ses-EPII'):
        require(ses == pair_session_id(epi, t1), 'Session differs from the Image IDs.')
    for field in ('epi_date', 't1_date'):
        scan_date(row[field])


def mapped_row(meta):
    from datetime import date
    epi, t1 = scan_date(meta['epi_date']), scan_date(meta['mt1_date'])
    return dict(subject_id=meta['ptid'], bids_subject_id='sub-' + meta['subject'],
                bids_session_id='ses-' + meta['execution_session_label'],
                epi_image_id='I' + image_id(meta['epi_image_id']), t1_image_id='I' + image_id(meta['mt1_image_id']),
                epi_date=epi, t1_date=t1, interval_days=str((date.fromisoformat(t1) - date.fromisoformat(epi)).days),
                epi_visit='', t1_visit='')


def study_inputs(root, original=None, dataset=None, *, selected=None):
    """Use the input recorded by the chosen BIDS conversion, even after a later Step 2 run."""
    bids = dataset or study_bids(root)
    if not bids and (study_folders(root).metadata / 'current.json').is_file():
        current = read_handoff(root)
        require(current.root.parent == root, 'External BIDS dataset: specify --bids explicitly.')
        bids = current.root
    raw = original
    if bids == root:
        return raw, bids
    if bids and not raw:
        paths = sorted(bids.glob('sub-*/sub-*_mapping.json'))
        if paths or (bids / VERIFICATION).is_file() or any(bids.glob('sub-*/subject.json')):
            if selected:
                labels = {'sub-' + subject.replace('_', '') for subject in selected}
                paths = [p for p in paths if p.parent.name in labels]
            require(paths, 'Missing participant mappings.')
            require(all(path.resolve() == path for path in paths), 'Redirected participant mapping.')
            mappings = [read_participant(path) for path in paths]
            sources = {bids.parent / session['Source']['Step2Root'] for mapping in mappings
                       for session in mapping['Sessions'] if 'Source' in session}
            # A copied participant is a complete input. Never follow its original
            # host's paths or substitute files from a different conversion.
            if len(sources) != 1:
                return None, bids
            source, = sources
            if source != root and source.parent != root:
                return None, bids
            require(source.resolve() == source, 'Redirected Step 2 source.')
            if not any((source / mapping['SubjectID']).is_dir() for mapping in mappings):
                return None, bids
            return source, bids
        receipt = bids / _selection_identity.EVIDENCE / 'conversion.json'
        require(receipt.resolve() == receipt, 'Redirected BIDS conversion record.')
        conversion = load(receipt, {})
        if conversion.get('source_layout') == 'Copied':
            source = Path(conversion['original'])
            require(source.resolve() == source and (source.parent == root or source == root),
                    'External or moved Step 2 inputs: specify --original explicitly.')
            raw = source
    if not raw:
        raw = next((root / name for name in (*STEP2_DIRS, 'nifti_from_dicom') if (root / name).is_dir()), None)
    return raw, bids


def discover(root, original=None, dataset=None, *, selected=None):
    legacy = (root / 'inputs/raw').is_dir() and not processing_path(root, 'Step04B').exists()
    imaging = root if legacy else processing_path(root, 'Step04B')
    if legacy:
        require(not dataset, 'A legacy runtime already has separate per-participant BIDS roots.')
        raw = original or root / 'inputs/raw'
        bids = None
    else:
        raw, default_bids = study_inputs(root, original, dataset, selected=selected)
        bids = default_bids or root / 'bids'
    status = load(root / 'status.json', {}) if legacy else {}
    require(not status.get('active_subjects'), 'The source still has active participants.')
    people, datasets = {}, {}
    def person(label):
        subject = ptid(label)
        if subject not in people:
            people[subject] = Bundle(subject, layout='legacy' if legacy else 'study', pairs=[],
                                     status='unprocessed', bids_subject='', images=[], review=[])
            people[subject].meta['format'] = SUBJECT_FORMAT
        return people[subject].meta

    for p in ([] if original or not raw else directories(raw)) + directories(imaging / 'results'):
        if PTID.fullmatch(p.name) and (not selected or p.name in selected):
            person(p.name)
    if legacy:
        for label, info in status.get('subjects', {}).items():
            if selected and ptid(label) not in selected:
                continue
            data = person(label)
            data.update(status=info.get('status', 'unknown'), blocker=info.get('blocker', ''), seed=status.get('seed'))
        for folder in directories(root / 'sources') + directories(root / 'runs'):
            subject = ptid(folder.name)
            if selected and subject not in selected:
                continue
            person(subject)
            path = folder / 'bids'
            if path.is_dir():
                datasets.setdefault(subject, path)
    else:
        labels = {prefix + subject.replace('_', '') for subject in selected or ()
                  for prefix in ('sub-', 'sub-ADNI')}
        folders = [bids / name for name in sorted(labels) if (bids / name).is_dir()] if labels else directories(bids)
        for p in folders:
            if p.name.startswith('sub-'):
                data = person(p.name)
                require(not data['bids_subject'], 'Duplicate subject labels.')
                data.update(bids_subject=p.name, status='BIDS')
                datasets[data['subject']] = bids
        from support.pipeline._session_mapping import merge_mapping
        portable = ((bids / VERIFICATION).is_file() or any(bids.glob('sub-*/subject.json'))
                    or any(bids.glob('sub-*/sub-*_mapping.json')))
        mapping = None if portable else merge_mapping(root)
        if mapping and mapping.is_file():
            for row in read(mapping, MAPPING_FIELDS[:7]):
                if selected and row['subject_id'] not in selected:
                    continue
                data = person(row['subject_id'])
                check_pair(row, data['subject'], data['bids_subject'] or row['bids_subject_id'])
                data['pairs'].append(row)
        load_mapping(bids, people, selected=bool(selected), isolated=bids == root and bool(selected))
        if not original:
            for subject, folder in datasets.items():
                sub = people[subject].meta['bids_subject']
                if (not raw or not (raw / subject).exists()) and (folder / mapping_path(sub)).is_file():
                    people[subject].meta['bids_only'] = True
    if selected:
        require(selected <= people.keys(), 'Unknown participant. Check the PTIDs with pack --dry-run.')
    require(people, 'No ADNI participants found in this study or legacy runtime.')
    for subject, bundle in sorted(people.items()):
        data = bundle.meta
        if legacy and subject in datasets:
            subs = [p.name for p in directories(datasets[subject]) if p.name.startswith('sub-')]
            require(len(subs) == 1 and ptid(subs[0]) == subject, 'Legacy BIDS subject mismatch.')
            data['bids_subject'] = subs[0]
        for path in sorted((raw / subject).glob('*/*.json')) if raw else []:
            found = re.search(r'_(\d{4}-\d\d-\d\d)_I(\d+)\.json$', path.name)
            if found:
                require(path.name.startswith(subject + '_'), 'Original file belongs to a different subject.')
                data['images'].append(dict(modality=path.parent.name, date=found[1], image_id='I' + found[2]))
        for path in sorted((imaging / 'results' / subject).glob('*/pair_metadata.json')):
            meta = load(path)
            row = mapped_row(meta)
            check_pair(row, subject, data['bids_subject'] or row['bids_subject_id'])
            existing = [r for r in data['pairs'] if r['bids_session_id'] == row['bids_session_id']]
            if existing:
                require(all(existing[0][k] == row[k] for k in MAPPING_FIELDS[:7]), 'Result conflicts with session mapping.')
            else:
                data['pairs'].append(row)
            if not legacy:
                data['status'] = 'preprocessed'
        if not legacy and raw and (raw / subject).is_dir() and not data['bids_subject'] and not data['pairs']:
            data['status'] = 'original_only'
    return people, datasets, raw, imaging, legacy


def owner(name):
    matches = re.findall(r'(?:^|/)(?:sub-)?(?:ADNI)?(\d{3}_?S_?\d{4,})(?=[_./-]|$)', name)
    ids = {ptid(value.replace('_', '')) for value in matches}
    require(len(ids) <= 1, f'Conflicting participant IDs in archive path: {name}')
    return next(iter(ids), None)


def shared_tree(people, shared, source, prefix, *, published=False, selected=False):
    """Partition mixed subject trees, including FreeSurfer folders and HTML reports."""
    if not source.is_dir():
        return
    for directory, folders, names in os.walk(source, onerror=raise_error):
        base = Path(directory)
        for name in list(folders):
            path = base / name
            if name in ('cache', 'work', 'templateflow', '.git') or name.startswith('._'):
                folders.remove(name)
            elif path.is_symlink():
                folders.remove(name)
                rel = path.relative_to(source).as_posix()
                if selected and owner(rel) not in (None, *people):
                    continue
                target = path.resolve(strict=True)
                require(target.is_relative_to(source.resolve()), f'External directory link: {path}')
                subject = owner(rel)
                require(owner(target.relative_to(source.resolve()).as_posix()) in (None, subject),
                        f'Participant mismatch in directory link: {path}')
                bundle = people[subject] if subject else shared
                if published and '/logs/reports/' in rel:
                    # A report mirror may point at the entire cohort FreeSurfer tree.
                    # Rebuild the relative directory link after every subject is installed.
                    bundle.meta.setdefault('links', {})[str(Path(prefix) / rel)] = str(
                        Path(prefix) / target.relative_to(source.resolve()))
                else:
                    tree(bundle, target, Path(prefix) / rel, allowed=source.resolve())
        for name in sorted(names):
            if name.startswith('._') or name in ('.DS_Store', 'license.txt') or name.endswith('.lock'):
                continue
            path = base / name
            rel = path.relative_to(source).as_posix()
            subject = owner(rel)
            if subject and subject not in people:
                if selected:
                    continue
                require(not published, f'No matching subject for derivative: {rel}')
                subject = None
            resolved = path.resolve()
            require(resolved.is_relative_to(source.resolve()), f'External file link: {path}')
            if path.is_symlink():
                require(owner(resolved.relative_to(source.resolve()).as_posix()) in (None, subject),
                        f'Participant mismatch in file link: {path}')
            if not subject and prefix == '03-imaging/analysis':
                shared.add(Path('evidence') / prefix / rel, path)
            else:
                (people[subject] if subject else shared).add(Path(prefix) / rel, path)


def raise_error(error):
    raise error


def tool_versions(root):
    versions = {}
    for path in sorted(root.glob('*/dataset_description.json')):
        for generator in load(path).get('GeneratedBy', []):
            name, version = generator.get('Name'), generator.get('Version')
            if name and version:
                record_versions(versions, {name: version})
    return versions


def archive_binding(root, people, shared, datasets, *, selected=False):
    """Keep the pinned revision only. External binding directories may contain unrelated files."""
    from support.pipeline._bound_plans import NAMES
    from support.pipeline import _preprocessing_inputs as inputs

    imaging = processing_path(root, 'Step04B')
    cohort = load(imaging / 'cohort.json')
    manifest = imaging / inputs.MANIFEST
    if manifest.is_file() and (cohort is None or Path(cohort['receipt']) == manifest):
        require(manifest.resolve() == manifest and (cohort is None or digest(manifest) == cohort['sha256']),
                'Step 3 input list changed.')
        record = load(manifest)
        require(record.get('version') == inputs.VERSION and {str(p.resolve()) for p in datasets.values()}
                == {record['bids_root']}, 'Use the Step 3 dataset recorded by preprocessing.')
        shared.add(Path('evidence/03-imaging') / inputs.MANIFEST, manifest)
        keys = {item['epi_key'] for item in [*record['plans'], *record['skipped']] if item['ptid'] in people}
        records = inputs.image_records(imaging, record, keys=keys if selected else None)
        for item in [*record['plans'], *record['skipped']]:
            name = f"I{item['epi_image_id']}.json"
            if name in records:
                bundle = people[item['ptid']]
                relative = '03-imaging/images/' + name
                bundle.add(relative, records[name])
                bundle.expected[relative] = record['image_records'][name]
        return {}
    if cohort is not None:
        receipt = Path(cohort['receipt'])
        expected = cohort['sha256']
    else:
        folder = step_path(root, 'Step04A')
        if not folder.exists():
            folder = bids_state_dir(root)
        candidates = sorted(folder.glob('*/07.binding-receipt.json'))
        if len(candidates) > 1:
            roots = {str(path.resolve()) for path in datasets.values()}
            candidates = [p for p in candidates if load(p.parent / 'settings.json', {}).get('bids_roots')
                          == sorted(roots)]
            require(len(candidates) == 1, 'Choose a study with one Step 4A binding for this BIDS dataset.')
        if candidates:
            receipt, = candidates
        else:
            current = read_handoff(root)
            if not current or current.action != 'bind':
                return {}
            receipt = current.receipt
        expected = digest(receipt)
    require(receipt.name == '07.binding-receipt.json' and receipt.resolve() == receipt
            and digest(receipt) == expected, 'Binding receipt changed or redirected.')
    proof = load(receipt)
    inputs = proof['inputs']
    if 'preparation_0' in inputs or any((d / VERIFICATION).is_file() for d in datasets.values()):
        from support.pipeline._shared import proof_files
        proof_files(receipt)
        proof_files(inputs['pairing_receipt']['path'])
    prefix = Path('evidence/02-bids/binding')

    def keep(bundle, relative, record):
        path = receipt.parent / relative
        require(path == Path(record['path']) and path.resolve() == path, 'Unexpected binding evidence path.')
        bundle.add(prefix / relative, path)
        bundle.expected[str(prefix / relative)] = record['sha256']
        return path

    keep(shared, receipt.name, dict(path=receipt, sha256=expected))
    # A multi-participant receipt lists other people's input paths. Keep only
    # its fingerprint alongside each person's validated selection and corrections.
    for bundle in people.values():
        bundle.meta['binding_sha256'] = expected
    if len(people) == 1 and not selected:
        keep(next(iter(people.values())), receipt.name, dict(path=receipt, sha256=expected))
    for key, record in proof['outputs'].items():
        keep(shared, NAMES[key], record)
    if inputs.get('config', {}).get('path') == str(receipt.parent / 'settings.json'):
        keep(shared, 'settings.json', inputs['config'])
    if 'preparation_0' not in inputs:
        return {}
    report = load(keep(shared, 'metadata/preparation.json', inputs['preparation_0']))
    prepared = {}
    by_path = {entry['path']: entry['sha256'] for key, entry in inputs.items()
               if key.startswith(('prepared_json_', 'original_json_'))}
    for name, hashes in report['sidecars'].items():
        rel = Path(checked(name))
        require(len(rel.parts) == 4, 'Unexpected prepared sidecar path.')
        sub, session, folder, filename = rel.parts
        suffix = {'func': 'task-rest_bold', 'anat': 'T1w'}.get(folder)
        require(suffix and re.fullmatch(r'ses-EPII\d+T1I\d+', session)
                and filename == f'{sub}_{session}_{suffix}.json', 'Unexpected prepared sidecar path.')
        subject = ptid(rel.parts[0])
        if selected and subject not in people:
            continue
        dataset = datasets[subject].resolve()
        bundle = people[subject]
        require(rel.parts[0] == bundle.meta['bids_subject'] and str(dataset) == report['bids_root'],
                'Use --bids with the dataset recorded in the preparation.')
        raw = dataset / rel
        fixed = receipt.parent / 'metadata' / rel
        before, after = hashes['original_json_sha256'], hashes['repaired_json_sha256']
        if by_path.get(str(raw)) == after and not fixed.exists():
            require(raw.resolve() == raw, 'Redirected repaired BOLD sidecar.')
            require(digest(raw) == after, 'Repaired sidecar differs from the binding.')
            bundle.expected['bids/' + name] = after
            continue
        require(raw.resolve() == raw and fixed.resolve() == fixed, 'Redirected prepared sidecar.')
        require(by_path.get(str(raw)) == before and by_path.get(str(fixed)) == after,
                'Prepared sidecar does not match the binding.')
        keep(bundle, Path('metadata') / rel, dict(path=fixed, sha256=after))
        bundle.expected['bids/' + name] = before
        prepared[raw] = fixed, before, after
    return prepared


def add_public_records(folder, people, *, selected=False):
    """Require the PTID outputs and private records to describe the same completed run."""
    from support.start._subject_outputs import verified_subjects
    public = public_output(folder)
    if public == folder:
        return
    for subject, digest_value in verified_subjects(folder).items():
        if selected and subject not in people:
            continue
        require(subject in people, f'Unknown participant in {public}: {subject}')
        name = f'evidence/{folder.name}/{subject_filename(subject, folder.name)}'
        bundle = people[subject]
        record = subject_path(public / subject, folder.name)
        bundle.add(name, record)
        bundle.expected[name] = digest_value
        if folder.name == 'Step04B':
            decisions = {item['session']: item for item in load(record)['sessions']}
            for row in bundle.meta['pairs']:
                decision = decisions.get(row['bids_session_id'].removeprefix('ses-'))
                if decision and decision['status'] in ('held', 'skipped'):
                    row['status'] = decision['status']
                    row['phase_qc_reason'] = decision.get('reason', '')


def add_common_derivatives(shared, people):
    """Keep dataset descriptors and referenced assets. Never distribute cohort logs or tables."""
    by_tool = {}
    for bundle in people.values():
        for tool in {Path(name).parts[1] for name in bundle.files if name.startswith('derivatives/')}:
            by_tool.setdefault(tool, []).append(bundle)
    for name, (source, _) in shared.files.items():
        path = Path(name)
        if path.parts[:1] != ('derivatives',):
            continue
        relative = path.parts[2:]
        if (relative != ('dataset_description.json',) and relative[:1] != ('atlases',)
                and relative[:2] not in (('sourcedata', 'atlases'), ('sourcedata', 'freesurfer'))
                and relative != ('logs', 'CITATION.md')):
            continue
        for bundle in by_tool.get(path.parts[1], []):
            bundle.add(name, source)


def add_conversion_records(people, shared, scratch):
    """Split verified conversion rows before writing ZIPs, retaining the source checksum."""
    name = 'evidence/original/conversion-audit.tsv'
    if name not in shared.files:
        return
    audit = shared.files[name][0]
    raw = audit.parent
    rows = read(audit)
    checked_audit = rows and 'audit_sha256' in rows[0]
    if checked_audit:
        require(hasattr(_selection_identity, 'read_step2_audit'),
                'Use a pipeline version that supports the signed Step 2 audit.')
        rows = _selection_identity.read_step2_audit(raw)
    owners = {}
    for ptid, bundle in people.items():
        for item in bundle.meta['images']:
            iid = image_id(item['image_id'])
            require(owners.setdefault(iid, ptid) == ptid, 'Ambiguous conversion Image ID.')
    selected = {}
    for row in rows:
        iid = image_id(row['IMAGE_ID'])
        subject = row.get('PTID') or owners.get(iid)
        require(subject and owners.get(iid, subject) == subject, 'Conversion audit participant mismatch.')
        if subject in people:
            selected.setdefault(subject, []).append(row)
    fingerprint = digest(audit)
    shared.expected[name] = fingerprint
    for subject, items in selected.items():
        bundle = people[subject]
        bundle.meta['conversion_audit_sha256'] = fingerprint
        path = scratch / subject / audit.name
        path.parent.mkdir()
        if checked_audit:
            _selection_identity.write_step2_audit(path.parent, items)
        else:
            write(path, items)
        bundle.add(name, path)


def populate(root, info, include_work, *, selected=False):
    people, datasets, raw, imaging, legacy = info
    # Shared inputs are checked on the source host. Only participant evidence travels.
    shared = Bundle(SHARED)
    versions = {}
    prepared = {}
    if not legacy:
        post = processing_path(root, 'Step05')
        for folder in (imaging, post):
            if folder.exists():
                add_public_records(folder, people, selected=selected)
        derivative_roots = {derivative_root(imaging), derivative_root(post)}
        for directory in sorted(derivative_roots):
            record_versions(versions, tool_versions(directory))
        prepared = archive_binding(root, people, shared, datasets, selected=selected)
        if raw and raw.parent == root:
            legacy_source = raw / _selection_identity.EVIDENCE
            audits = [folder / 'conversion-audit.tsv' for folder in (raw, legacy_source)
                      if (folder / 'conversion-audit.tsv').exists() or (folder / 'conversion-audit.tsv').is_symlink()]
            require(len(audits) <= 1, 'Conflicting Step 2 conversion audits.')
            if audits:
                audit, = audits
                require(audit.is_file() and audit.resolve() == audit, 'Redirected conversion audit.')
                shared.add('evidence/original/conversion-audit.tsv', audit)
            prior = legacy_source / 'conversion.json'
            if prior.is_file() or prior.is_symlink():
                require(prior.resolve() == prior and prior.is_file(), 'Redirected conversion record.')
                name = 'evidence/original/sourcedata/conversion/conversion.json'
                shared.add(name, prior)
                shared.expected[name] = digest(prior)
                for bundle in people.values():
                    bundle.meta['conversion_sha256'] = shared.expected[name]
                if len(people) == 1 and not selected:
                    bundle, = people.values()
                    bundle.add(name, prior)
                    bundle.expected[name] = shared.expected[name]
        for name in ('cohort.json', 'preprocessed-pairs.json', 'preprocessing.yaml'):
            tree(shared, imaging / name, 'evidence/03-imaging/' + name, allowed=root)
        prior = 'evidence/03-imaging/analysis' if (post / 'processed-pairs.json').exists() else '03-imaging/analysis'
        shared_tree(people, shared, step_path(root, 'Step08') / 'analysis', prior, selected=selected)
        for directory in sorted(derivative_roots):
            shared_tree(people, shared, directory, 'derivatives', published=True, selected=selected)
        add_common_derivatives(shared, people)
        if (post / 'processed-pairs.json').is_file():
            from support.workflow._archive_review import capture
            capture(imaging, people, shared, datasets, prepared)
        elif (imaging / 'preprocessed-pairs.json').is_file():
            from support.pipeline._preprocessed_pairs import verified_handoff
            verified_handoff(imaging)
        if include_work:
            if imaging.parent.name == '.execution':
                for directory in (imaging, post):
                    shared_tree(people, shared, directory / 'work', 'evidence/work/' + directory.name, selected=True)
            else:
                shared_tree(people, shared, root / 'work', 'evidence/work', selected=selected)
    else:
        for name in ('timing', 'postprocessing', 'seed_policy', 'control', 'config', 'validation', 'logs'):
            shared_tree(people, shared, root / name, 'evidence/' + name, selected=selected)

    for subject, bundle in sorted(people.items()):
        data = bundle.meta
        data['versions'] = dict(versions)
        sub = data['bids_subject']
        if raw and not data.get('bids_only'):
            tree(bundle, raw / subject, 'original/' + subject, allowed=raw.resolve())
        if sub:
            dataset = datasets[subject]
            tree(bundle, dataset / sub, 'bids/' + sub, allowed=dataset.resolve(), skip=('subject.json',))
            subject_record = dataset / sub / 'subject.json'
            if subject_record.exists() or subject_record.is_symlink():
                path = dataset / mapping_path(sub)
                require(path.is_file(), f'Missing Step 3 participant mapping: {path}')
                step3_subject(path, read_participant(path))
                bundle.add('evidence/Step03/subject.json', subject_record)
                bundle.expected['evidence/Step03/subject.json'] = digest(subject_record)
            if legacy:
                for name in OPTIONAL_BIDS_FILES:
                    tree(bundle, dataset / name, Path('evidence/bids') / name, allowed=dataset.resolve())
            for row in data['pairs']:
                session = dataset / sub / row['bids_session_id']
                if session.is_dir():
                    for kind, suffix, field in [('func', 'bold', 'epi_image_id'), ('anat', 'T1w', 't1_image_id')]:
                        files = list((session / kind).glob('*_' + suffix + '.json'))
                        require(len(files) == 1, f'Expected one {kind} sidecar in {session}')
                        meta = load(files[0])
                        require(any(files[0].with_suffix(ext).is_file() for ext in ('.nii', '.nii.gz')), 'Missing paired NIfTI.')
                        if meta.get('ImageID') is not None:
                            require(image_id(meta['ImageID']) == image_id(row[field]), 'BIDS Image ID conflict.')
                        if kind == 'func':
                            if repair := prepared.get(files[0].resolve()):
                                meta = load(repair[0])
                            row['phase_encoding_direction'] = meta.get('PhaseEncodingDirection', '')
        if legacy:
            runtime = root / 'runs' / ('ADNI' + subject.replace('_', ''))
            tree(bundle, runtime, 'evidence/runtime', include_work=include_work, allowed=root)
        else:
            for row in data['pairs']:
                case = 'I' + image_id(row['epi_image_id'])
                source = imaging / 'cases' / case
                if source.is_dir():
                    for child in source.iterdir():
                        if child.name not in ('results', 'runs') and not child.name.endswith('.lock'):
                            tree(bundle, child, Path('evidence/cases') / case / child.name,
                                 include_work=include_work, allowed=root)
        for pair in directories(imaging / 'results' / subject):
            prefix = Path('03-imaging/results') / subject / pair.name
            tree(bundle, pair, prefix, include_work=include_work, allowed=root)
            if not legacy:
                post_pair = postprocessing_pair(post, pair)
                if post_pair != pair:
                    tree(bundle, post_pair, prefix, include_work=include_work, allowed=root)
            record_versions(data['versions'], tool_versions(pair))
            for path in (pair if legacy else post_pair).glob('s10/*/configuration.json'):
                config = load(path)
                if config.get('xcpd_version'):
                    record_versions(data['versions'], {'XCP-D': config['xcpd_version']})
                if 'random_seed' in config:
                    data.setdefault('seed', config['random_seed'])
            for tool in (('mriqc', 'fmriprep') if legacy else ('mriqc',)):
                tree(bundle, pair / tool, 'derivatives/' + tool, skip=('logs',), allowed=root)
            if legacy:
                for attempt in pair.glob('s10/*/runs/*/attempt-*'):
                    record = load(attempt / 'execution.json', {})
                    valid = load(attempt / 'output_validation.json', {})
                    if record.get('exit_code') == 0 and valid.get('xcpd_status') == 'success':
                        tree(bundle, attempt / 'derivatives', 'derivatives/xcp_d', skip=('logs',), allowed=root)
        require(bundle.files or data['pairs'] or data['status'] != 'unprocessed', f'Empty participant {subject}')
    return shared


def master(directory, subjects):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    book = Workbook()
    sheet = book.active
    sheet.title = 'Participants'
    sheet.append(['Subject ID', 'EPI Image ID', 'T1 Image ID', 'EPI date', 'T1 date', 'Session',
                  'Processing status', 'Phase encoding', 'Phase QC', 'Reason', 'Package'])
    line = 1
    for data in sorted(subjects, key=lambda item: item['subject']):
        for row in data['pairs'] or [{}]:
            def original(modality, key):
                return ', '.join(im[key] for im in data['images'] if im['modality'] == modality)
            subject = data['subject']
            sheet.append([subject, row.get('epi_image_id', original('EPI', 'image_id')),
                          row.get('t1_image_id', original('T1', 'image_id')), row.get('epi_date', original('EPI', 'date')),
                          row.get('t1_date', original('T1', 'date')), row.get('bids_session_id', ''),
                          row.get('status', data['status']), row.get('phase_encoding_direction', ''),
                          row.get('phase_qc_status', ''), row.get('phase_qc_reason') or data.get('blocker') or '',
                          subject + '.zip'])
            line += 1
            for column in range(1, 12):
                sheet.cell(line, column).data_type = 's'
    for cell, width in zip(sheet[1], [18, 19, 19, 16, 16, 31, 32, 18, 22, 58, 22]):
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor='25445C')
        sheet.column_dimensions[get_column_letter(cell.column)].width = width
    sheet.freeze_panes = 'B2'
    sheet.auto_filter.ref = sheet.dimensions
    book.save(directory / 'processing_master.xlsx')


def pack(root, output, *, subjects=None, include_work=False, include_clinical=False, dry_run=False,
         original=None, dataset=None, events=None):
    if events is not None and events.console is not None:
        events.emit('work', 'Locating participant folders and checking study inputs')
    participant = dataset or root
    if participant.name.startswith('sub-'):
        subject = ptid(participant.name)
        require((participant / (participant.name + '_mapping.json')).is_file(), 'Missing participant mapping.')
        require(subjects is None or list(subjects) == [subject], 'Subject selection differs from the input folder.')
        subjects = [subject]
        dataset = participant.parent
        if root == participant:
            root = dataset
    elif any(root.glob('sub-*/sub-*_mapping.json')):
        require(dataset is None or dataset == root, 'Conflicting BIDS inputs.')
        dataset = root
        # Preserve the full study backup when an existing Step 3 entry point
        # has matching originals or processing outputs alongside it.
        raw, _ = study_inputs(root.parent, original, dataset, selected=subjects)
        if raw or any(step_path(root.parent, step).is_dir() for step in ('Step04A', 'Step04B', 'Step05')):
            root = root.parent
    elif (root.name in (*STEP2_DIRS, *STEP3_DIRS) or (root / 'dataset_description.json').is_file()
          or (root / _selection_identity.EVIDENCE / 'conversion.json').is_file()):
        if dataset is None and (root / 'dataset_description.json').is_file():
            dataset = root
        if original is None and root.name in STEP2_DIRS:
            original = root
        raw, bids = study_inputs(root.parent, original, dataset, selected=subjects)
        if bids and (raw or (bids / VERIFICATION).is_file() or any(bids.glob('sub-*/subject.json'))
                     or any(bids.glob('sub-*/sub-*_mapping.json'))):
            require(root in (raw, bids), 'This is not the active input. Specify the study, --original and --bids.')
            root = root.parent
    for source in (original, dataset):
        require(source is None or source.is_dir(), f'Missing input directory: {source}')
    with ExitStack() as locks:
        if not dry_run:
            folders = []
            for step in ('Step04B', 'Step05'):
                scoped = processing_subjects(root, step)
                if scoped:
                    folders.extend(path for ptid, path in scoped.items() if not subjects or ptid in subjects)
                else:
                    folders.append(processing_path(root, step))
            folders.extend(step_path(root, step) for step in ('Step07', 'Step08'))
            active = dataset or study_bids(root)
            if not active or not (active / VERIFICATION).is_file():
                folders.append(step_path(root, 'Step01'))
            for folder in dict.fromkeys([*folders, original or root / STEP2_DIRS[0], active, bids_state_dir(root)]):
                if folder is None:
                    continue
                path = folder / '.running.lock'
                if path.is_file():
                    file = locks.enter_context(path.open('rb'))
                    fcntl.flock(file, fcntl.LOCK_SH | fcntl.LOCK_NB)
        if subjects is not None:
            require(subjects and len(subjects) == len(set(subjects)), 'Choose each PTID only once.')
            require(all(PTID.fullmatch(s) for s in subjects), 'Unknown participant. Check the PTIDs with pack --dry-run.')
        scoped = processing_subjects(root, 'Step04B')
        if scoped:
            if not subjects:
                raw, bids = study_inputs(root, original, dataset)
                subjects = set(scoped)
                if raw:
                    subjects.update(p.name for p in directories(raw) if PTID.fullmatch(p.name))
                if bids:
                    subjects.update(ptid(p.name) for p in directories(bids) if p.name.startswith('sub-'))
            groups = {}
            for subject in sorted(subjects):
                if events is not None and events.console is not None:
                    events.emit('work', f'{subject} · Checking input folders and mappings')
                with processing_subject(subject):
                    groups[subject] = discover(root, original, dataset, selected={subject})
            info = ({s: group[0][s] for s, group in groups.items()},
                    {s: group[1][s] for s, group in groups.items() if s in group[1]},
                    next(iter(groups.values()))[2], step_path(root, 'Step04B'), False)
        else:
            groups = None
            info = discover(root, original, dataset, selected=set(subjects) if subjects else None)
        mapped = {folder for subject, folder in info[1].items()
                  if 'bids/' + mapping_path(info[0][subject].meta['bids_subject']).as_posix()
                  in info[0][subject].expected}
        with archiving_step3(mapped):
            return pack_study(root, output, info, include_work, dry_run, include_clinical=include_clinical,
                              subjects=subjects, events=events, groups=groups)


def pack_study(root, output, info, include_work, dry_run, *, subjects=None, include_clinical=False, events=None,
               groups=None):
    people = info[0]
    if subjects is not None:
        require(subjects and len(subjects) == len(set(subjects)), 'Choose each PTID only once.')
        require(set(subjects) <= people.keys(), 'Unknown participant. Check the PTIDs with pack --dry-run.')
        people = {subject: people[subject] for subject in subjects}
    rich = events is not None and events.console is not None
    if rich:
        events.emit('check', f'✓ Found {len(people):,} participants')
        held = sum(str(b.meta['status']).startswith('held') for b in people.values())
        if held:
            events.emit('warning', f'{held:,} participants on hold in the source study', count=held)
    else:
        print(f'Found {len(people)} participants in {root}.')
    if dry_run:
        inventory = [(subject, bundle.meta['status'], len(bundle.meta['pairs']))
                     for subject, bundle in sorted(people.items())]
        if rich:
            events.emit('plan', 'Preview packing', participants=len(people), inventory=inventory)
        else:
            for subject, status, pairs in inventory:
                print(subject, status, pairs, 'mapped pairs')
        return
    with destination(output, [root, info[2] or root, *set(info[1].values())], participants=people) as stage:
        if rich:
            events.emit('work', 'Checking participant inputs, processing records and QC evidence')
        inventories = []
        if groups:
            for subject, group in groups.items():
                if rich:
                    events.emit('work', f'{subject} · Checking processing records and QC evidence')
                with processing_subject(subject):
                    shared = populate(root, group, include_work, selected=True)
                    add_profiles(group[3], group[0], shared.meta.get('policy', {}))
                    add_conversion_records(group[0], shared, stage.parent)
                    inventories.append(shared)
        else:
            shared = populate(root, info, include_work, selected=bool(subjects))
            add_conversion_records(info[0], shared, stage.parent)
            add_profiles(info[3], people, shared.meta.get('policy', {}))
            inventories.append(shared)
        if info[1] and not info[4]:
            from support.workflow._archive_inputs import add_inputs
            dataset = next(iter(info[1].values()))
            add_inputs(dataset, people, selected=bool(subjects), isolated=dataset == root and bool(subjects))
            ready = sum('step4a' in bundle.meta for bundle in people.values())
            message = f'Step 4A evidence included in {ready} of {len(people)} participant ZIPs.'
            if ready < len(people):
                message += ' Missing scan ages or source QC require reviewed inputs for Step 7.'
            if rich:
                if ready < len(people):
                    events.emit('warning', message, count=len(people) - ready)
                else:
                    events.emit('check', f'✓ {message}')
            else:
                print(message)
        if include_clinical:
            from support.workflow._archive_clinical import add_clinical
            add_clinical(root, people)
        for bundle in people.values():
            for row in bundle.meta['pairs']:
                row.setdefault('status', bundle.meta['status'])
        for i, (subject, bundle) in enumerate(sorted(people.items()), 1):
            require(all(Path(key).name.casefold() != 'participants.tsv'
                        and source.resolve().name.casefold() != 'participants.tsv'
                        for key, (source, _) in bundle.files.items()),
                    'A cohort participant table cannot be packed in a participant ZIP.')
            progress = None
            if rich:
                dataset = info[1].get(subject)
                source = dataset / bundle.meta['bids_subject'] if dataset and bundle.meta['bids_subject'] else root
                progress = events.console.begin_zip(subject, source, i - 1, len(people), packing=True)
            name, record = bundle.write(stage, progress=progress)
            if rich:
                events.emit('pack', 'Writing archives', completed=i, total=len(people))
            else:
                print(f'{name}: {record["files"]} paths, {record["unique_files"]} unique files', flush=True)
        if rich:
            events.emit('work', 'Rechecking source checksums and file identities')
        for shared in inventories:
            for name, expected in shared.expected.items():
                require(name in shared.files and digest(shared.files[name][0]) == expected,
                        f'Bound input changed: {name}')
        for bundle in [*people.values(), *inventories]:
            bundle.stable()
        if rich:
            events.emit('work', 'Publishing participant ZIPs')
    if rich:
        events.emit('verified', '✓ Participant ZIPs saved', participants=len(people),
                    archives=len(people), pairs=sum(len(b.meta['pairs']) for b in people.values()),
                    receipt=str(output.expanduser().resolve()))
    else:
        print(f'Packed {len(people)} participants into {output}')
