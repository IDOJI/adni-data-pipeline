"""Reproduce historical sessions without updating current study handoffs."""
from collections import Counter, defaultdict
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import hashlib
import json
import shutil
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from support.pipeline._scan_contract import bids_sidecar
from support.pipeline._shared import new_output, proof_files, sha

source = import_module('🔴03-bids.code.internal._02_25_original_to_bids')
from legacy.migration.code import _02_03_convert_dicom as _convert_dicom
AUDIT_FIELDS = _convert_dicom.AUDIT_FIELDS
EVIDENCE = _convert_dicom.EVIDENCE
GENERATOR = _convert_dicom.GENERATOR
HASH_FIELDS = _convert_dicom.HASH_FIELDS
HeldSeries = _convert_dicom.HeldSeries
conversion_stems = _convert_dicom.conversion_stems
original_stem = _convert_dicom.original_stem
pair_mapping = _convert_dicom.pair_mapping
publish_pairs = _convert_dicom.publish_pairs
save = _convert_dicom.save
selected_rows = _convert_dicom.selected_rows
write_bids_metadata = _convert_dicom.write_bids_metadata
write_evidence = _convert_dicom.write_evidence


def import_pair(original, dataset, row, bids_stem, managed, work, *, audit_only):
    iid = row['IMAGE_ID']
    stem = original_stem(row)
    relative = stem.with_suffix('.nii.gz')
    image, sidecar = original / relative, original / stem.with_suffix('.json')
    rec = None if managed is None else managed.get(iid)
    if any(p.resolve() != p for p in (image, sidecar)):
        raise ValueError(f'Redirected Original path for I{iid}')
    if not image.is_file() or not sidecar.is_file():
        if rec is not None:
            raise ValueError(f'Recorded Original pair missing for I{iid}')
        raise HeldSeries(f'Missing Original NIfTI/JSON pair at {stem}')
    if managed is not None and rec is None:
        raise ValueError(f'Original pair has no matching conversion evidence for I{iid}')

    staged = work / 'image.nii.gz'
    shutil.copyfile(image, staged)
    nifti_hash = sha(staged)
    data = sidecar.read_bytes()
    json_hash = hashlib.sha256(data).hexdigest()
    if sha(image) != nifti_hash:
        raise ValueError(f'Original image changed during import for I{iid}')
    dicom_record = None
    if rec is not None:
        dicom_record = source.validate_dicom_record(original, row, rec, relative, nifti_hash, json_hash,
                                                      audit_only=audit_only)

    try:
        meta = json.loads(data)
    except ValueError as exc:
        raise HeldSeries('Invalid Original sidecar JSON') from exc
    normalized = bids_sidecar(staged, meta, row, external=rec is None)
    if row['SERIES_UID']:
        normalized['SeriesInstanceUID'] = row['SERIES_UID']
    normalized['ImageID'] = iid
    if row['MODALITY'] == 'EPI':
        normalized['TaskName'] = 'rest'
    output = dataset / bids_stem.with_suffix('.nii.gz')
    output.parent.mkdir(parents=True, exist_ok=True)
    staged.rename(output)
    output_json = dataset / bids_stem.with_suffix('.json')
    if normalized == meta:
        output_json.write_bytes(data)
    else:
        save(output_json, normalized)
    if dicom_record is not None:
        path, content = dicom_record
        (dataset / path).write_bytes(content)
    return dict(SOURCE_PTID=row['PTID'], STUDY_DATE=row['MRI_STUDY_DATE'], MODALITY=row['MODALITY'],
                SOURCE_IMAGE_ID=iid, SERIES_UID=normalized.get('SeriesInstanceUID', ''),
                NIFTI_SHA256=nifti_hash, BIDS_NIFTI=str(output.relative_to(dataset)),
                CONVERTED_JSON_SHA256=sha(output_json), DICOM_MANIFEST_SHA256=rec['DICOM_MANIFEST_SHA256'] if dicom_record else '',
                ORIGINAL_NIFTI=str(relative), ORIGINAL_JSON_SHA256=json_hash)


def convert_original_to_bids(receipt, original, destination):
    if not original.is_dir():
        raise ValueError(f'Missing NIfTI directory: {original}')
    new_output(destination, [original, receipt.parent] if receipt else [original])
    selection_hash = sha(receipt) if receipt else None
    proof = proof_files(receipt) if receipt else None
    rows = selected_rows(proof) if proof else source.discover_rows(original)
    mapping = pair_mapping(proof, rows) if proof else None
    managed, run = source.managed_records(original)
    if managed is not None and run['selection_sha256'] != selection_hash:
        raise ValueError('Original conversion evidence or Stage 1 selection changed')
    uid_counts = Counter(r['SERIES_UID'] for r in rows)
    destination.parent.mkdir(parents=True, exist_ok=True)
    records, audits = [], []
    scans = defaultdict(list)
    with TemporaryDirectory(dir=destination.parent, prefix='.adni-bids-') as tmp:
        dataset = Path(tmp) / 'rawdata'
        directory = dataset / EVIDENCE
        (directory / 'series').mkdir(parents=True)
        for row, (sub, ses, stem) in zip(rows, conversion_stems(rows, mapping), strict=True):
            report = {key: row[key] for key in AUDIT_FIELDS[:5]}
            audits.append(report)
            try:
                if receipt and (not row['SERIES_UID'] or uid_counts[row['SERIES_UID']] != 1):
                    raise HeldSeries('Stage 1 series UID missing or ambiguous')
                with TemporaryDirectory(dir=tmp) as work:
                    record = import_pair(original, dataset, row, stem, managed, Path(work),
                                         audit_only=bool(run and run.get('audit_only')))
            except HeldSeries as exc:
                report.update(status='held', reason=str(exc), bids_nifti='')
                continue
            records.append(record)
            report.update(status='converted', reason='', bids_nifti=record['BIDS_NIFTI'])
            if mapping is None:
                scans[sub, ses].append({'filename': str(Path(record['BIDS_NIFTI']).relative_to(Path(sub, ses)))})
        audit_fields = list(AUDIT_FIELDS)
        if mapping is not None:
            records, audits, scans = publish_pairs(dataset, mapping, records, audits)
            audit_fields.append('bids_session_id')
        write_bids_metadata(dataset, scans, [{'Name': GENERATOR}], paired=mapping is not None)
        write_evidence(directory, records, audits, [*HASH_FIELDS, 'ORIGINAL_NIFTI', 'ORIGINAL_JSON_SHA256'],
                       audit_fields, receipt, selection_hash, source_layout='Original', original=str(original),
                       session_scheme='image_ids' if mapping is not None else None)
        if receipt:
            proof_files(receipt)
        if (receipt and sha(receipt) != selection_hash) or destination.exists():
            raise ValueError('Selection changed or BIDS destination already exists')
        dataset.rename(destination)
    return len({r['SOURCE_IMAGE_ID'] for r in records}), len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('nifti_dir', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--selection', type=Path)
    args = parser.parse_args()
    selection = args.selection.resolve(strict=True) if args.selection else None
    done, total = convert_original_to_bids(selection, args.nifti_dir.resolve(), args.destination.resolve())
    if done != total:
        parser.error('Incomplete conversion. Review the conversion audit.')


if __name__ == '__main__':
    main()
