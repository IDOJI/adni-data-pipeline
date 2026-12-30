"""Discover private studies and split their portable files by participant."""
from pathlib import Path
from contextlib import ExitStack
import fcntl
import json
import os
import re

from support.workflow._archive_batch import add_batch, load_mapping, record_versions
from support.workflow._archive_files import Bundle, FORMAT, INDEX, PTID, SHARED, checked, destination, digest, encoded, require
from support.pipeline._shared import read
from support.pipeline._participant_metadata import VERIFICATION, participant_source
from support.pipeline import _scan_contract as _selection_identity
from support.start._step_paths import derivative_root, step_path, study_folders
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


def study_inputs(root, original=None, dataset=None):
    """Use the input recorded by the chosen BIDS conversion, even after a later Step 2 run."""
    bids = dataset or study_bids(root)
    if not bids and (study_folders(root).metadata / 'current.json').is_file():
        current = read_handoff(root)
        require(current.root.parent == root, 'External BIDS dataset: specify --bids explicitly.')
        bids = current.root
    raw = original
    if bids and not raw:
        receipt = bids / _selection_identity.EVIDENCE / 'conversion.json'
        require(receipt.resolve() == receipt, 'Redirected BIDS conversion record.')
        conversion = load(receipt, {})
        if (bids / VERIFICATION).is_file():
            # Original acquisitions are optional for a relocated Step 3 study.
            paths = sorted(bids.glob('sub-*/sub-*_mapping.json'))
            if not paths:
                raise ValueError('Missing participant mappings.')
            from support.pipeline._participant_metadata import read_participant
            source = bids.parent / read_participant(paths[0])['Sessions'][0]['Source']['Step2Root']
            if (source != root and source.parent != root) or not source.is_dir():
                return None, bids
            if source == root and not any((root / read_participant(path)['SubjectID']).is_dir() for path in paths):
                return None, bids
        if not conversion:
            source = participant_source(bids)
            if source:
                conversion = dict(source, source_layout='Copied')
        if conversion.get('source_layout') == 'Copied':
            source = Path(conversion['original'])
            require(source.resolve() == source and (source.parent == root or source == root),
                    'External or moved Step 2 inputs: specify --original explicitly.')
            raw = source
    if not raw:
        raw = next((root / name for name in (*STEP2_DIRS, 'nifti_from_dicom') if (root / name).is_dir()), None)
    return raw, bids


def discover(root, original=None, dataset=None):
    legacy = (root / 'inputs/raw').is_dir() and not step_path(root, 'Step04B').exists()
    imaging = root if legacy else step_path(root, 'Step04B')
    if legacy:
        require(not dataset, 'A legacy runtime already has separate per-participant BIDS roots.')
        raw = original or root / 'inputs/raw'
        bids = None
    else:
        raw, default_bids = study_inputs(root, original, dataset)
        bids = default_bids or root / 'bids'
    status = load(root / 'status.json', {}) if legacy else {}
    require(not status.get('active_subjects'), 'The source still has active participants.')
    people, datasets = {}, {}
    def person(label):
        subject = ptid(label)
        if subject not in people:
            people[subject] = Bundle(subject, layout='legacy' if legacy else 'study', pairs=[],
                                     status='unprocessed', bids_subject='', images=[], review=[])
        return people[subject].meta

    for p in ([] if original or not raw else directories(raw)) + directories(imaging / 'results'):
        if PTID.fullmatch(p.name):
            person(p.name)
    if legacy:
        for label, info in status.get('subjects', {}).items():
            data = person(label)
            data.update(status=info.get('status', 'unknown'), blocker=info.get('blocker', ''), seed=status.get('seed'))
        for folder in directories(root / 'sources') + directories(root / 'runs'):
            subject = ptid(folder.name)
            person(subject)
            path = folder / 'bids'
            if path.is_dir():
                datasets.setdefault(subject, path)
    else:
        for p in directories(bids):
            if p.name.startswith('sub-'):
                data = person(p.name)
                require(not data['bids_subject'], 'Duplicate subject labels.')
                data.update(bids_subject=p.name, status='BIDS')
                datasets[data['subject']] = bids
        mapping = study_folders(root).metadata / 'bids_session_mapping.tsv'
        if mapping.is_file() and not (bids / VERIFICATION).is_file():
            for row in read(mapping, MAPPING_FIELDS[:7]):
                data = person(row['subject_id'])
                check_pair(row, data['subject'], data['bids_subject'] or row['bids_subject_id'])
                data['pairs'].append(row)
        load_mapping(bids, people)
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
    match = re.search(r'(?:^|/)(?:sub-)?(?:ADNI)?(\d{3}_?S_?\d{4,})(?=[_./-]|$)', name)
    return ptid(match[1].replace('_', '')) if match else None


def shared_tree(people, shared, source, prefix, *, published=False):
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
                target = path.resolve(strict=True)
                require(target.is_relative_to(source.resolve()), f'External directory link: {path}')
                rel = path.relative_to(source).as_posix()
                subject = owner(rel)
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
                require(not published, f'No matching subject for derivative: {rel}')
                subject = None
            require(path.resolve().is_relative_to(source.resolve()), f'External file link: {path}')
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


def archive_binding(root, people, shared, datasets):
    """Keep the pinned revision only. External binding directories may contain unrelated files."""
    from support.pipeline._bound_plans import NAMES
    from support.pipeline import _preprocessing_inputs as inputs

    imaging = step_path(root, 'Step04B')
    cohort = load(imaging / 'cohort.json')
    manifest = imaging / inputs.MANIFEST
    if manifest.is_file() and (cohort is None or Path(cohort['receipt']) == manifest):
        require(manifest.resolve() == manifest and (cohort is None or digest(manifest) == cohort['sha256']),
                'Step 3 input list changed.')
        record = load(manifest)
        require(record.get('version') == inputs.VERSION and {str(p.resolve()) for p in datasets.values()}
                == {record['bids_root']}, 'Use the Step 3 dataset recorded by preprocessing.')
        shared.add(Path('evidence/03-imaging') / inputs.MANIFEST, manifest)
        records = inputs.image_records(imaging, record)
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


def populate(root, info, include_work):
    people, datasets, raw, imaging, legacy = info
    shared = Bundle(SHARED, layout='legacy' if legacy else 'study', subjects=sorted(people))
    versions = {}
    prepared = {}
    if not legacy:
        post = step_path(root, 'Step05')
        review = step_path(root, 'Step07')
        exports = step_path(root, 'Step08')
        derivative_roots = {derivative_root(imaging), derivative_root(post)}
        for directory in sorted(derivative_roots):
            record_versions(versions, tool_versions(directory))
        prepared = archive_binding(root, people, shared, datasets)
        metadata = study_folders(root).metadata
        skip = set()
        if bids_state_dir(root) == metadata and metadata.is_dir():
            skip = {'current.json', 'nifti.json'}
            skip.update(p.name for p in metadata.iterdir() if re.fullmatch(r'binding(?:-\d+)?', p.name))
        tree(shared, metadata, 'evidence/metadata', skip=skip, allowed=root)
        if raw and raw.parent == root:
            tree(shared, raw / 'sourcedata/conversion', 'evidence/original/sourcedata/conversion', allowed=raw)
        if any((d / VERIFICATION).is_file() for d in datasets.values()):
            if (imaging / 'cohort.json').is_file():
                from support.pipeline._session_mapping import study_quality
                quality = study_quality(root)
                tree(shared, quality, 'evidence/01-selection/source-qc', allowed=quality)
        else:
            tree(shared, step_path(root, 'Step01'), 'evidence/01-selection', allowed=root)
        tree(shared, study_folders(root).review, 'evidence/review', allowed=root)
        # The archive format is independent of local folder names.
        for directory, names in (
                (imaging, ('resources', 'cohort.json', 'preprocessed-pairs.json',
                           'fmriprep-publication.json', 'preprocessing.yaml')),
                (post, ('postprocessing', 'processed-pairs.json', 'xcp_d-publication.json', 'xcpd.json')),
                (review, ('finalization.json', 'clinical', 'inclusion'))):
            for name in names:
                tree(shared, directory / name, 'evidence/03-imaging/' + name, skip=('cache',), allowed=root)
        if post != imaging:
            tree(shared, post / 'resources', 'evidence/Step05/resources', skip=('cache',), allowed=root)
        if review != post:
            tree(shared, review / 'postprocessing', 'evidence/Step07/postprocessing', skip=('cache',), allowed=root)
        prior = 'evidence/03-imaging/analysis' if (post / 'processed-pairs.json').exists() else '03-imaging/analysis'
        shared_tree(people, shared, exports / 'analysis', prior)
        for directory in sorted(derivative_roots):
            shared_tree(people, shared, directory, 'derivatives', published=True)
        if datasets:
            dataset = next(iter(datasets.values()))
            for path in sorted(dataset.iterdir()):
                if not path.name.startswith(('sub-', '.')) and path.name != 'dataset_description.json':
                    prefix = 'evidence/bids' if path.name in ('sourcedata', VERIFICATION, *OPTIONAL_BIDS_FILES) else 'bids'
                    skip = {p.name for p in path.glob('sub-*.json')} if path.name == 'sourcedata' else set()
                    tree(shared, path, Path(prefix) / path.name, skip=skip, allowed=dataset.resolve())
        if (post / 'processed-pairs.json').is_file():
            from support.workflow._archive_review import capture
            capture(imaging, people, shared, datasets, prepared)
    else:
        for name in ('status.json', 'status.html', 'timing', 'postprocessing', 'seed_policy', 'control', 'config',
                     'validation', 'logs'):
            path = root / name
            if path.is_dir():
                shared_tree(people, shared, path, 'evidence/' + name)
            elif path.exists():
                shared.add('evidence/' + name, path)

    for subject, bundle in sorted(people.items()):
        data = bundle.meta
        data['versions'] = dict(versions)
        sub = data['bids_subject']
        if sub and (datasets[subject] / VERIFICATION).is_file() and not raw:
            data['bids_only'] = True
        elif raw:
            tree(bundle, raw / subject, 'original/' + subject, allowed=raw.resolve())
        if sub:
            dataset = datasets[subject]
            bundle.add('bids/dataset_description.json', dataset / 'dataset_description.json')
            tree(bundle, dataset / sub, 'bids/' + sub, allowed=dataset.resolve())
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
            record_versions(data['versions'], tool_versions(pair))
            for path in pair.glob('s10/*/configuration.json'):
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
    if include_work and not legacy:
        tree(shared, root / 'work', 'evidence/work', include_work=True, allowed=root)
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


def pack(root, output, *, include_work=False, dry_run=False, original=None, dataset=None, events=None):
    if (root.name in (*STEP2_DIRS, *STEP3_DIRS) or (root / 'dataset_description.json').is_file()
            or (root / _selection_identity.EVIDENCE / 'conversion.json').is_file()):
        if dataset is None and (root / 'dataset_description.json').is_file():
            dataset = root
        if original is None and root.name in STEP2_DIRS:
            original = root
        raw, bids = study_inputs(root.parent, original, dataset)
        if bids and (raw or (bids / VERIFICATION).is_file()) and (bids / 'dataset_description.json').is_file():
            require(root in (raw, bids), 'This is not the active input. Specify the study, --original and --bids.')
            root = root.parent
    for source in (original, dataset):
        require(source is None or source.is_dir(), f'Missing input directory: {source}')
    with ExitStack() as locks:
        if not dry_run:
            folders = [step_path(root, step) for step in ('Step04B', 'Step05', 'Step07', 'Step08')]
            active = dataset or study_bids(root)
            if not active or not (active / VERIFICATION).is_file():
                folders.append(step_path(root, 'Step01'))
            for folder in dict.fromkeys([*folders, bids_state_dir(root)]):
                path = folder / '.running.lock'
                if path.is_file():
                    file = locks.enter_context(path.open('rb'))
                    fcntl.flock(file, fcntl.LOCK_SH | fcntl.LOCK_NB)
        info = discover(root, original, dataset)
        return pack_study(root, output, info, include_work, dry_run, events=events)


def pack_study(root, output, info, include_work, dry_run, *, events=None):
    people = info[0]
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
    with destination(output, [root, info[2] or root, *set(info[1].values())]) as stage:
        if rich:
            events.emit('work', 'Collecting BIDS files, processing records and batch metadata')
        shared = populate(root, info, include_work)
        add_batch(stage, root, info[3], people, shared)
        if info[1] and not info[4]:
            from support.workflow._archive_inputs import add_inputs
            add_inputs(next(iter(info[1].values())), people)
            ready = sum('step4a' in bundle.meta for bundle in people.values())
            message = f'Step 4A evidence included in {ready} of {len(people)} participant ZIPs.'
            if rich:
                if ready < len(people):
                    events.emit('warning', message, count=len(people) - ready)
                else:
                    events.emit('check', f'✓ {message}')
            else:
                print(message)
        if shared.meta.get('policy') and 'evidence/01-selection/source-qc/artifact.json' in shared.files:
            from support.pipeline._scan_age import write_scan_ages
            ages = stage / 'scan-age.tsv'
            write_scan_ages(root, ages)
            shared.add('evidence/scan-age.tsv', ages)
        entries = {}
        bundles = [*people.values(), shared]
        if rich:
            events.emit('pack', 'Writing archives', completed=0, total=len(bundles))
        for bundle in bundles:
            name, record = bundle.write(stage)
            entries[name] = record
            if rich:
                events.emit('pack', 'Writing archives', completed=len(entries), total=len(bundles))
            else:
                print(f'{name}: {record["files"]} paths, {record["unique_files"]} unique files', flush=True)
        master(stage, [b.meta for b in people.values()])
        for bundle in bundles:
            bundle.stable()
        (stage / 'scan-age.tsv').unlink(missing_ok=True)
        (stage / INDEX).write_bytes(encoded(dict(format=FORMAT, archives=entries,
                                               batch_sha256=digest(stage / 'batch_metadata.json'),
                                               workbook_sha256=digest(stage / 'processing_master.xlsx'))))
    if rich:
        events.emit('verified', '✓ Source files checked and archive index saved', participants=len(people),
                    archives=len(entries), pairs=sum(len(b.meta['pairs']) for b in people.values()),
                    receipt=str(output.expanduser().resolve() / INDEX))
    else:
        print(f'Packed {len(people)} participants into {output}')
