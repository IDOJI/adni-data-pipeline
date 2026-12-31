"""Convert selected DICOM series and preserve dcm2niix sidecars byte for byte."""
from collections import Counter, defaultdict
from contextlib import nullcontext
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import zlib
from tempfile import TemporaryDirectory

import nibabel as nib
import pydicom

from support.start._step_paths import study_folders
from support.pipeline._scan_contract import (
    AUDIT_FIELDS, PARTICIPANT, STEP2_AUDIT, HeldSeries, image_id, original_stem, pair_mapping,
    check_failure_folder, publish_failure_report, read_step2_audit, scan_date, selected_rows,
    validate_image, verify_payload, write_step2_audit,
)
from support.pipeline._shared import new_output, read_json, resident_sha, sha
from support.pipeline._participant_metadata import selection_from_stage, write_subject
from support.start._error_log import append_errors, failure_folder, new_error_sheet
from support.start._events import ExecutionEvents
from support.start._study import existing

HEADER_TAGS = ['SeriesInstanceUID', 'SOPInstanceUID', 'Modality', 'PatientID', 'StudyDate',
               'AcquisitionDate', 'AcquisitionDateTime', 'Rows', 'Columns', 'NumberOfFrames',
               'ImageType', 'NumberOfTemporalPositions']


def conversion_selection(receipt):
    """Check only the published tables consumed by conversion. Step 1 owns raw CSV validation."""
    proof = read_json(receipt)
    outputs = proof['outputs']
    for name in ('candidates', 'download', 'mapping'):
        if name == 'mapping' and name not in outputs:
            continue  # Older selections list individual scans only.
        item = outputs[name]
        if resident_sha(item['path']) != item['sha256']:
            raise ValueError(f"Step 2 selection file changed: {item['path']}")
    return proof


def source_index(root, ids):
    if not root.is_dir():
        raise ValueError(f'Missing extracted DICOM directory: {root}')
    locations = defaultdict(list)

    def report_error(error):
        raise error  # An unreadable branch could contain a second copy of a selected series.

    for parent, directories, _ in os.walk(root, onerror=report_error):
        for name in directories:
            if re.fullmatch(r'[Ii]?[0-9]+', name):
                iid = image_id(name)
                if iid in ids:
                    path = Path(parent) / name
                    # A bare number can also name a delivery batch above the participant.
                    if name.isdigit() and not any(PARTICIPANT.fullmatch(part) for part in
                                                  (root.name, *path.parent.relative_to(root).parts)):
                        continue
                    locations[iid].append(path)
    return locations


def check_source_path(root, src, row):
    """Identify the participant and scan date within the supplied download tree."""
    parts = (root.name, *src.parent.relative_to(root).parts)
    participants = {part for part in parts if PARTICIPANT.fullmatch(part)}
    if src.resolve() != src or participants != {row['PTID']}:
        raise HeldSeries('Source path is redirected or its participant identity disagrees with Stage 1')
    dates = set()
    for part in parts[parts.index(row['PTID']) + 1:]:
        try:
            dates.add(scan_date(part.split('_', 1)[0]))
        except ValueError:
            continue  # Series names and download wrappers can occur at any depth.
    if dates != {row['MRI_STUDY_DATE']}:
        raise HeldSeries('Missing, conflicting or mismatched acquisition date in the source path')


def series_files(src):
    """Enumerate the same source instances before and after conversion."""
    for path in sorted(src.rglob('*')):
        if any(p.startswith('.') for p in path.relative_to(src).parts) or path.name.upper() == 'DICOMDIR':
            continue
        if path.is_symlink():
            raise HeldSeries('Unexpected symbolic link in the source series')
        if path.is_dir() and re.fullmatch(r'[Ii][0-9]+', path.name):
            raise HeldSeries('Nested Image ID folder inside the source series')
        if not path.is_file() or path.suffix.lower() in ('.txt', '.xml', '.json', '.csv'):
            continue
        yield path


def snapshot_series(src, inputs, row):
    """Stage each instance and collect its frame layout independently of the converter."""
    inputs.mkdir()
    evidence = []
    instances = set()
    layouts = Counter()
    for path in series_files(src):
        staged = inputs / f'{len(evidence):07}.dcm'
        shutil.copyfile(path, staged)
        try:
            header = pydicom.dcmread(staged, stop_before_pixels=True, specific_tags=HEADER_TAGS, force=True)
            uid = str(header.SeriesInstanceUID or '')
            instance = str(header.SOPInstanceUID or '')
            dates = {scan_date(str(header[k].value)[:8]) for k in
                     ('StudyDate', 'AcquisitionDate', 'AcquisitionDateTime') if k in header and header[k].value}
        except (AttributeError, ValueError, EOFError) as exc:
            raise HeldSeries(f'Unreadable DICOM identity in {path.name}') from exc
        if (header.get('Modality') != 'MR' or uid != row['SERIES_UID'] or not uid or not header.SeriesInstanceUID.is_valid
                or not instance or not header.SOPInstanceUID.is_valid or instance in instances):
            raise HeldSeries('DICOM modality, series UID or unique instance identity disagrees')
        if dates and dates != {row['MRI_STUDY_DATE']}:
            raise HeldSeries('DICOM date differs from Stage 1')
        patient = re.fullmatch(r'(?:ADNI[_-]?)?(\d{3})_?S_?(\d{4,})', str(header.get('PatientID', '')), re.I)
        if patient and '_S_'.join(patient.groups()) != row['PTID']:
            raise HeldSeries('DICOM participant differs from Stage 1')
        filename_id = re.search(r'(?:^|_)I(\d+)(?:\.|$)', path.name, re.I)
        if filename_id and image_id(filename_id[1]) != row['IMAGE_ID']:
            raise HeldSeries('DICOM filename Image ID differs from its IDA folder')
        try:
            rows, columns = int(header.Rows), int(header.Columns)
            frames = int(header.get('NumberOfFrames', 1))
            count = header.get('NumberOfTemporalPositions')
            positions = int(count) if count is not None else None
            if min(rows, columns, frames) < 1 or (positions is not None and positions < 1):
                raise ValueError
        except (AttributeError, TypeError, ValueError, OverflowError) as exc:
            raise HeldSeries(f'Invalid DICOM frame dimensions in {path.name}') from exc
        mosaic = 'MOSAIC' in (header.get('ImageType') or [])
        layouts[rows, columns, mosaic, positions] += frames
        instances.add(instance)
        evidence.append(dict(file=str(path.relative_to(src)), sop_instance_uid=instance, sha256=sha(staged)))
    if not evidence:
        raise HeldSeries('No DICOM instances')
    if len(layouts) != 1:
        raise HeldSeries('Inconsistent DICOM frame dimensions or temporal positions')
    (rows, columns, mosaic, positions), frames = next(iter(layouts.items()))
    return evidence, dict(rows=rows, columns=columns, frames=frames, mosaic=mosaic, temporal_positions=positions)


def check_conversion(nii, meta, row, layout):
    """Read the full payload and compare it with the DICOM frame inventory."""
    try:
        verify_payload(nii)
        validate_image(nii, meta, row)
        shape = tuple(int(n) for n in nib.load(nii).shape)
    except (OSError, EOFError, zlib.error, nib.filebasedimages.ImageFileError) as exc:
        raise HeldSeries('Unreadable or truncated NIfTI payload') from exc
    volumes = shape[3] if len(shape) == 4 else 1
    if layout['temporal_positions'] is not None and volumes != layout['temporal_positions']:
        raise HeldSeries('NIfTI volume count differs from DICOM temporal positions')
    if layout['mosaic']:
        # One mosaic frame encodes a volume including padded tiles.
        if layout['frames'] != volumes:
            raise HeldSeries('NIfTI volume count differs from DICOM mosaic count')
    else:
        slices, extra = divmod(layout['frames'], volumes)
        # dcm2niix may reorder the three spatial axes when orienting a T1w scan.
        expected = sorted((layout['rows'], layout['columns'], slices))
        if extra or sorted(shape[:3]) != expected:
            raise HeldSeries(f"NIfTI shape {shape} disagrees with {layout['frames']} DICOM frames "
                             f"of {layout['rows']} x {layout['columns']}")
    return dict(dicom=layout, nifti_shape=shape)


def reject_nonfinite(value):
    raise ValueError(f'Non-finite JSON number: {value}')


def convert_one(exe, src, row, work, dataset, stem, options):
    inputs, products = work / 'inputs', work / 'outputs'
    files, layout = snapshot_series(src, inputs, row)
    products.mkdir()
    result = subprocess.run([exe, *options, '-o', products, inputs], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, errors='replace')
    if result.returncode:
        lines = result.stdout.strip().splitlines()
        detail = next((line for line in reversed(lines) if 'error' in line.lower()), '')
        reason = f'dcm2niix exited with code {result.returncode}'
        raise HeldSeries(f'{reason} — {detail[:300]}' if detail else reason)
    images = list(products.glob('*.nii*'))
    if len(images) != 1 or not images[0].name.endswith('.nii.gz') or list(products.glob('*.bv*')):
        raise HeldSeries('Expected one compressed MR image; review split, diffusion or missing outputs')
    nii = images[0]
    sidecar = nii.with_suffix('').with_suffix('.json')
    # %j is read independently by dcm2niix from the input DICOMs.
    if (nii.is_symlink() or sidecar.is_symlink()
            or not re.fullmatch(re.escape(row['SERIES_UID']) + r'(?:_[A-Za-z0-9_-]+)?', nii.name[:-7])
            or set(products.glob('*.json')) != {sidecar}):
        raise HeldSeries('Converter output UID or matching sidecar is ambiguous')
    try:
        meta = json.loads(sidecar.read_text(encoding='utf-8'), parse_constant=reject_nonfinite)
    except ValueError as exc:
        raise HeldSeries('Invalid converter sidecar JSON') from exc
    check = check_conversion(nii, meta, row, layout)
    check['instances'] = len(files)
    try:
        current = {str(path.relative_to(src)): sha(path) for path in series_files(src)}
    except OSError as exc:
        raise HeldSeries('Cannot re-read DICOM files after conversion') from exc
    if current != {item['file']: item['sha256'] for item in files}:
        raise HeldSeries('DICOM files changed during conversion')
    # Hash the same DICOM manifest as older batches without publishing it.
    source = dict(image_id=row['IMAGE_ID'], source_dir=str(src), series_uid=row['SERIES_UID'],
                  options=options, instances=files)
    digest = hashlib.sha256((json.dumps(source, indent=2, allow_nan=False) + '\n').encode()).hexdigest()
    output = dataset / (str(stem) + '.nii.gz')
    output.parent.mkdir(parents=True, exist_ok=True)
    nii.rename(output)
    json_output = sidecar.rename(dataset / (str(stem) + '.json'))
    record = dict(original_nifti=str(output.relative_to(dataset)), NIFTI_SHA256=sha(output),
                  CONVERTED_JSON_SHA256=sha(json_output), DICOM_MANIFEST_SHA256=digest)
    return record, check


def failed_pairs(audits, pairs):
    """Report both IDs even when neither scan produced an image."""
    errors = {}
    for row in audits:
        if row['status'] != 'converted':
            errors['I' + row['IMAGE_ID']] = f"{row['MODALITY']} ({row['status']}) — {row['reason']}"
    if pairs is not None:
        for pair in pairs:
            epi, t1 = pair['epi_image_id'], pair['t1_image_id']
            messages = [errors[token] for token in (epi, t1) if token in errors]
            if messages:
                yield pair['subject_id'], epi, t1, '\n'.join(messages)
        return

    # Older selections can list individual scans without recording their partners.
    for row in audits:
        token = 'I' + row['IMAGE_ID']
        if token in errors:
            epi, t1 = (token, '') if row['MODALITY'] == 'EPI' else ('', token)
            yield row['PTID'], epi, t1, errors[token]


def convert(receipt, dicom, destination, *, events=None):
    if events is None:
        events = ExecutionEvents()
    selection_hash = sha(receipt)
    proof = conversion_selection(receipt)
    rows = selected_rows(proof)
    pairs = pair_mapping(proof, rows) if 'mapping' in proof['outputs'] else None
    new_output(destination, [dicom, receipt.parent])
    exe = shutil.which('dcm2niix')
    if not exe:
        raise ValueError('Install dcm2niix and put its executable on PATH.')
    version = subprocess.run([exe, '--version'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    match = re.search(r'v?1\.0\.\d{8}', version.stdout)
    if not match:
        raise ValueError('Could not identify the installed dcm2niix version.')
    locations = source_index(dicom, {r['IMAGE_ID'] for r in rows})
    epi = sum(row['MODALITY'] == 'EPI' for row in rows)
    events.emit('discovery', 'Selected DICOM series', participants=len({row['PTID'] for row in rows}),
                epi=epi, t1=len(rows) - epi, version=match.group())
    uids = Counter(r['SERIES_UID'] for r in rows)
    options = ['-g', 'i', '-b', 'y', '-ba', 'y', '-z', 'y', '-w', '2', '-f', '%j']
    converted, audits, checks = 0, [], {}
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix='.adni-convert-') as tmp:
        dataset = Path(tmp) / 'dataset'
        dataset.mkdir()
        events.emit('convert', 'Converting DICOM series', completed=0, total=len(rows), converted=0)
        for row in rows:
            iid = row['IMAGE_ID']
            report = {key: row[key] for key in AUDIT_FIELDS[:5]}
            report.update(status='held', reason='', SERIES_UID=row['SERIES_UID'], dcm2niix_version=match.group(),
                          options=json.dumps(options), selection=str(receipt), selection_sha256=selection_hash)
            matches = locations[iid]
            report['dicom_source_dirs'] = json.dumps([str(p) for p in sorted(matches)], ensure_ascii=False)
            audits.append(report)
            try:
                if not matches:
                    report['status'] = 'missing_dicom'
                    raise HeldSeries('Selected Image ID was not found in the download')
                if len(matches) != 1:
                    raise HeldSeries('Multiple source folders for the same Image ID')
                src = matches[0]
                check_source_path(dicom, src, row)
                if not row['SERIES_UID'] or uids[row['SERIES_UID']] != 1:
                    raise HeldSeries('Stage 1 series UID missing or ambiguous')
                with TemporaryDirectory(dir=tmp) as work:
                    record, check = convert_one(exe, src, row, Path(work), dataset, original_stem(row), options)
            except HeldSeries as exc:
                report['reason'] = str(exc)
            else:
                checks[iid] = check
                converted += 1
                report.update(status='converted', **record)
            events.emit('convert', 'Converting DICOM series', completed=len(audits), total=len(rows),
                        converted=converted)
        write_step2_audit(dataset, audits)
        for ptid in {row['PTID'] for row in audits if row['status'] == 'converted'}:
            records = [r for r in audits if r['PTID'] == ptid]
            files = {}
            for record in records:
                if record['status'] == 'converted':
                    image = Path(record['original_nifti']).relative_to(ptid)
                    files[str(image)] = record['NIFTI_SHA256']
                    files[str(image.with_suffix('').with_suffix('.json'))] = record['CONVERTED_JSON_SHA256']
            for name, expected in files.items():
                path = dataset / ptid / name
                if path.resolve() != path or resident_sha(path) != expected:
                    raise ValueError(f'Converted file changed before publication: {path}')
            write_subject(dataset / ptid, 'Step02', ptid, scans=records, files_sha256=files,
                          conversion_checks={r['IMAGE_ID']: checks[r['IMAGE_ID']] for r in records
                                             if r['status'] == 'converted'},
                          selection=selection_from_stage(receipt, ptid, selection_hash),
                          selection_sha256=selection_hash)
        report = Path(tmp) / 'report'
        if converted < len(rows):
            target = failure_folder(destination)
            check_failure_folder(target, [dicom, receipt.parent])
            report.mkdir(mode=0o700)
            sheet = new_error_sheet(('Subject ID', 'EPI Image ID', 'T1 Image ID', 'Error Message'),
                                    (20, 18, 18, 85))
            append_errors(sheet, failed_pairs(audits, pairs), 4)
            sheet.parent.save(report / 'failed_scans.xlsx')
        if sha(receipt) != selection_hash or destination.exists():
            raise ValueError('Selection changed or output already exists. Use a fresh conversion directory.')
        conversion_selection(receipt)
        events.emit('publish', 'Publish NIfTI images and JSON sidecars')
        publication = publish_failure_report(report, target) if converted < len(rows) else nullcontext()
        with publication:
            dataset.rename(destination)
    return converted, len(rows)


def convert_images(args, destination, selection):
    dicom = (args.dicom or study_folders(args.study).dicom).expanduser().resolve()
    events = args.events
    events.emit('start', 'Convert DICOM to NIfTI', study=str(args.study), original=str(dicom),
                destination=str(destination), batch_id=args.study.name, selection=str(selection))
    receipt = existing(selection)
    done, total = convert(receipt, dicom, destination, events=events)
    audit = destination / STEP2_AUDIT
    rows = read_step2_audit(destination)
    counts = Counter(row['status'] for row in rows)
    if (len(rows) != total or counts['converted'] != done
            or counts['held'] + counts['missing_dicom'] != total - done):
        raise ValueError('Conversion audit does not match the selected and converted Image IDs.')
    for row in rows:
        if row['status'] != 'converted':
            image = {'epi' if row['MODALITY'] == 'EPI' else 't1': row['IMAGE_ID']}
            args.errors.add(row['reason'], status='Held', subject=row['PTID'], evidence=audit, **image)
    if events.console is None:
        print(f'Converted {done}/{total} Image IDs. See {audit}')
    events.emit('audit', 'Conversion audit', audit=str(audit))
    if done != total:
        events.emit('warning', f"Held {counts['held']:,}  ·  Missing DICOM {counts['missing_dicom']:,}",
                    count=total - done)
        report = failure_folder(destination) / 'failed_scans.xlsx'
        raise ValueError(f'Some images are held or missing. Review {report}')
    events.emit('verified', 'Conversion audit verified')
