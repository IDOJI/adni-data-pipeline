"""Validate the conversion and prepare only evidence-backed sidecars outside the BIDS dataset."""
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory

from support.pipeline._shared import proof_files, read, read_json, sha, unchanged

conversion = import_module('🔴03-bids.code._02_03_convert_dicom')
EVIDENCE = conversion.EVIDENCE
HASH_FIELDS = conversion.HASH_FIELDS
image_id = conversion.image_id
phase = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code._02_27_restore_phase_encoding')
phase_repairs = phase.phase_repairs
timing_source = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code._02_28_recover_timing')
philips_repairs = timing_source.philips_repairs


def verify_conversion(dataset, receipt):
    directory = dataset / EVIDENCE
    run = read_json(directory / 'conversion.json')
    hashes = directory / 'conversion-hashes.csv'
    if run.get('source_layout') == 'Original' and not run.get('selection_sha256'):
        raise ValueError('BIDS was organized without a Stage 1 selection. Convert the NIfTI files into a fresh '
                         'BIDS directory with the selection receipt before binding.')
    if (sha(receipt) != run['selection_sha256'] or sha(hashes) != run['evidence_sha256']
            or sha(directory / 'conversion-audit.tsv') != run['audit_sha256']):
        raise ValueError('Direct conversion evidence or selection receipt changed.')
    evidence = read(hashes, HASH_FIELDS)
    previous = run.get('phase_encoding')
    if previous and previous['repairs']:
        phase_repairs(dataset, directory, proof_files(receipt), evidence,
                      recorded=previous, timing=run.get('philips_nfq'))
    if run.get('philips_nfq'):
        audit = run['philips_nfq']
        # Re-read the Stage 1 NFQ row and reproduce the only allowed metadata change.
        philips_repairs(dataset, proof_files(receipt), [dict(r) for r in evidence], audit.get('path'), recorded=audit)
    for row in evidence:
        iid = image_id(row['SOURCE_IMAGE_ID'])
        output = dataset / row['BIDS_NIFTI']
        sidecar = output.with_suffix('').with_suffix('.json')
        if (not output.is_relative_to(dataset) or output.resolve() != output or sidecar.resolve() != sidecar
                or not output.is_file() or not sidecar.is_file()):
            raise ValueError('Recorded BIDS file is missing or moved for I' + iid)
        meta = read_json(sidecar)
        if meta.get('ImageID') != iid or meta.get('SeriesInstanceUID', '') != row['SERIES_UID']:
            raise ValueError('Image ID or series UID changed at the recorded BIDS path for I' + iid)
        if run.get('session_scheme') == 'image_ids':
            if sha(output) != row['NIFTI_SHA256'] or sha(sidecar) != row['CONVERTED_JSON_SHA256']:
                raise ValueError('Image or sidecar changed at the recorded pair path for I' + iid)
        if run.get('source_layout') == 'Original':
            if run.get('session_scheme') != 'image_ids' and sha(output) != row['NIFTI_SHA256']:
                raise ValueError('Original-to-BIDS image changed for I' + iid)
            if not row['DICOM_MANIFEST_SHA256']:
                continue  # An externally prepared Original pair has no DICOM instance manifest.
        path = directory / 'series' / ('I' + iid + '.json')
        if sha(path) != row['DICOM_MANIFEST_SHA256']:
            raise ValueError('DICOM source evidence changed for I' + iid)
        source = read_json(path)
        if (source['image_id'], source['series_uid']) != (iid, row['SERIES_UID']) or not source['instances']:
            raise ValueError('DICOM source identity differs for I' + iid)
    return hashes


def _check_files(folder, expected):
    if folder.resolve() != folder or not folder.is_dir():
        raise ValueError('Missing or redirected preparation directory.')
    actual = {p.relative_to(folder): sha(p) for p in folder.rglob('*') if p.is_file() and p.resolve() == p}
    if actual != expected or any(p.is_symlink() for p in folder.rglob('*')):
        raise ValueError('Prepared metadata or repair evidence changed. Use a fresh binding folder.')


def _repair_sources(direction, timing, proof):
    """Pin only sources used for a repair. Unavailable optional inputs can leave a pair on hold."""
    sources = {}
    if direction and direction['repairs']:
        sources.update({item['path']: item['sha256'] for item in direction['sources'].values()})
    if timing and timing['repairs']:
        sources.update(timing.get('sources') or {timing['path']: timing['sha256']})
        registry = Path(proof['inputs']['source_qc_receipt']['path']).with_name('qc_registry_summary.json')
        if registry.is_file():
            tables = read_json(registry)['sources']
            if 'MRIQC' in tables:
                sources[tables['MRIQC']['path']] = tables['MRIQC']['sha256']
    unchanged(sources)
    return sources


def prepare_metadata(dataset, proof, hashes, out, *, philips_nfq=None):
    """Stage BOLD JSON only. Keep original images and the conversion receipt unchanged."""
    dataset, out = Path(dataset).resolve(), Path(out).resolve()
    if out.is_relative_to(dataset) or dataset.is_relative_to(out):
        raise ValueError('Keep preparation outputs separate from the BIDS dataset.')
    records = [r for r in read(hashes, HASH_FIELDS) if r['MODALITY'] == 'EPI']
    out.mkdir(parents=True, exist_ok=True)
    target = out / 'metadata'
    prepared, originals = {}, {}
    with TemporaryDirectory(dir=out, prefix='.prepare-') as tmp:
        stage, publish = Path(tmp) / 'work', Path(tmp) / 'metadata'
        publish.mkdir()
        for record in records:
            rel = Path(record['BIDS_NIFTI']).with_suffix('').with_suffix('.json')
            source = dataset / rel
            if (rel.is_absolute() or '..' in rel.parts or source.resolve() != source or rel in originals
                    or not rel.name.endswith('_bold.json') or not record['SOURCE_IMAGE_ID'].isdecimal()):
                raise ValueError('Unexpected or duplicate BOLD path in the conversion evidence.')
            copy = stage / rel
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_bytes(source.read_bytes())
            originals[rel] = record['CONVERTED_JSON_SHA256']
            if sha(copy) != originals[rel]:
                raise ValueError('BOLD sidecar changed before preparation.')
        direction = phase_repairs(stage, stage / EVIDENCE, proof, records, images_root=dataset)
        timing = philips_repairs(stage, proof, records, philips_nfq, images_root=dataset)
        tables = _repair_sources(direction, timing, proof)
        changed = {}
        for record in records:
            rel = Path(record['BIDS_NIFTI']).with_suffix('').with_suffix('.json')
            before, after = originals[rel], record['CONVERTED_JSON_SHA256']
            if before == after:
                continue
            if sha(stage / rel) != after or sha(dataset / rel) != before:
                raise ValueError('BOLD sidecar changed during preparation.')
            (publish / rel).parent.mkdir(parents=True, exist_ok=True)
            (stage / rel).rename(publish / rel)
            prepared[dataset / rel] = target / rel
            changed[str(rel)] = dict(original_json_sha256=before, repaired_json_sha256=after)
        report = dict(bids_root=str(dataset), phase_encoding=direction, philips_nfq=timing, sidecars=changed)
        conversion.save(publish / 'preparation.json', report)
        expected = {p.relative_to(publish): sha(p) for p in publish.rglob('*') if p.is_file()}
        if not target.exists() and not target.is_symlink():
            publish.rename(target)
        _check_files(target, expected)
        sources = {'preparation_0': target / 'preparation.json'}
        for n, path in enumerate(sorted(tables)):
            sources[f'repair_source_{n}'] = Path(path)
        for n, (raw, updated) in enumerate(prepared.items()):
            sources[f'original_json_{n}'] = raw
            sources[f'prepared_json_{n}'] = updated
    return prepared, sources
