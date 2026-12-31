#!/usr/bin/env python3
"""Bind IDA collection rows to source QC and propose date-based EPI/T1 pairs.

This stage inventories metadata only. It neither downloads images nor approves
preprocessing or scientific inclusion. Visit labels are retained as provenance.
"""
from __future__ import annotations

from importlib import import_module
import sys
from pathlib import Path
import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
import re
import shutil
from tempfile import TemporaryDirectory

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from support.pipeline._shared import REPO, new_output, read, sha, snapshot, unchanged, verify_bundle, write
pairing = import_module('🔴01-selection.code.image_selection._01_07_pair_scans')
_series_evidence = import_module('🔴01-selection.code.image_selection._01_06_series_evidence')
equipment = _series_evidence.equipment
series_class = _series_evidence.series_class

from support.pipeline import _scan_contract as _selection_identity
MAPPING_FIELDS = _selection_identity.MAPPING_FIELDS
VERSION = _selection_identity.VERSION
image_id = _selection_identity.image_id
pair_session_id = _selection_identity.pair_session_id
scan_date = _selection_identity.scan_date

NAMES = {'candidates': '00.candidate-images.csv', 'policy': '01.pairing-policy.json',
         'pool': '02.t1-reference-pool.csv', 'links': '03.epi-t1-candidates.csv',
         'epi': '04.epi-analysis-manifest.csv', 'review': '05.pairing-review.csv',
         'summary': '06.summary.json', 'receipt': '07.run-manifest.json',
         'rows': '08.collection-row-audit.csv', 'download': '09.download-candidates.txt',
         'pending_download': '10.download-for-qc-review.csv',
         'selected_subjects': 'selected_subject_list.csv', 'mapping': 'bids_session_mapping.tsv'}
ALIASES = {
    'IMAGE_ID': ('IMAGE_ID', 'Image Data ID', 'Image ID', 'Image_ID', 'image_id'),
    'PTID': ('PTID', 'Subject', 'Subject ID', 'Subject_ID', 'ParticipantID'),
    'MRI_STUDY_DATE': ('MRI_STUDY_DATE', 'Acq Date', 'Acquisition Date', 'Scan_Date', 'StudyDate', 'Study Date'),
    'SEARCH_PHASE': ('Phase', 'SEARCH_PHASE'),
    'DESCRIPTION': ('Description', 'Series Description', 'SeriesDescription'),
    'IMAGING_PROTOCOL': ('Imaging Protocol', 'Imaging.Protocol'),
    'SERIES_UID': ('SERIES_UID', 'SeriesInstanceUID', 'dicom_SeriesInstanceUID'),
    'VISCODE': ('VISCODE', 'VISCODE2', 'Visit'),
    'MANUFACTURER': ('MANUFACTURER', 'Manufacturer', 'ImagingProtocol___Manufacturer'),
    'SCANNER_MODEL': ('SCANNER_MODEL', 'ManufacturersModelName', 'Mfg Model', 'ImagingProtocol___MfgModel'),
    'FIELD_STRENGTH': ('FIELD_STRENGTH', 'MagneticFieldStrength', 'Field Strength', 'ImagingProtocol___FieldStrength'),
    'ACCELERATION': ('ACCELERATION',),
}
QC_FIELDS = ('QC_STATUS', 'QUALITY', 'SERIES_SELECTED', 'QC_REASON', 'QC_WARNINGS',
             'QC_SOURCE_ROWS', 'QC_MATCH_METHODS', 'SOURCE_QC_STATUS',
             'NFQ_RAW_QC_STATUS', 'NFQ_RAW_REASON', 'NFQ_RAW_SOURCE_ROWS')


def truth(value):
    return str(value).strip().lower() in {'true', '1', 'yes'}


def phase(value):
    token = str(value).replace(' ', '').upper()
    if token not in {'ADNI1', 'ADNIGO', 'ADNI2', 'ADNI3', 'ADNI4'}:
        raise ValueError('Declare each collection phase explicitly: ADNI1/ADNIGO/ADNI2/ADNI3/ADNI4')
    return token


def cell(row, name, columns):
    """Accept explicit mappings or unambiguous known export headings."""
    if name in columns:
        if name == 'MRI_STUDY_DATE' and re.sub('[^a-z0-9]', '', columns[name].lower()) in {'archivedate','visit','viscode','viscode2','examdate'}:
            raise ValueError('Date mapping must identify an imaging acquisition date')
        if columns[name] not in row:
            raise ValueError('Mapped collection column is missing: ' + columns[name])
        value = str(row[columns[name]]).strip()
        if name == 'VISCODE':
            return json.dumps({columns[name]: value} if value else {})
        return value
    found = [str(row[k]).strip() for k in ALIASES[name] if str(row.get(k, '')).strip()]
    # VISCODE and Visit are distinct source labels, not competing identity keys.
    if name == 'VISCODE':
        return json.dumps({k: row[k] for k in ALIASES[name] if row.get(k)}, sort_keys=True)
    if len(set(found)) > 1:
        raise ValueError('Conflicting collection columns for ' + name + '; provide an explicit mapping')
    return found[0] if found else ''


def load_quality(directory):
    receipt = verify_bundle(directory, 'source_qc_v1')
    if 'image_qc.tsv' not in receipt['outputs_sha256']:
        raise ValueError('Source QC receipt must bind image_qc.tsv')
    result = {}
    for row in read(Path(directory) / 'image_qc.tsv', ('IMAGE_ID', 'PTID', 'MRI_STUDY_DATE', 'MODALITY', 'SOURCE_QC_STATUS', 'SPINE_SERIES_TYPE', 'SPINE_DESCRIPTION')):
        iid = image_id(row['IMAGE_ID'])
        if iid in result:
            raise ValueError('Duplicate Image ID in source QC')
        if row['SOURCE_QC_STATUS'] not in {'pass', 'pending', 'blocked'}:
            raise ValueError('Unsupported source QC state')
        result[iid] = row
    return result


def normalize_collections(collections, quality):
    images, audit = {}, []
    for collection in collections:
        columns = collection.get('columns', {})
        if set(columns) - set(ALIASES):
            raise ValueError('Unsupported collection column mapping')
        declared_phase = phase(collection['phase']) if 'phase' in collection else None
        declared_modality = collection.get('modality')
        if declared_modality not in {None, 'T1', 'EPI'}:
            raise ValueError('Collection modality must be T1 or EPI; omit only for a source-QC classified mixed export')
        path = Path(collection['path']).resolve()
        rows = read(path)
        if not rows:
            raise ValueError('Empty collection export')
        for number, raw in enumerate(rows, 1):
            iid = image_id(cell(raw, 'IMAGE_ID', columns))
            q = quality.get(iid, {})
            ptid = cell(raw, 'PTID', columns)
            if not re.fullmatch(r'\d{3}_S_\d{4,}', ptid):
                raise ValueError('Invalid or missing collection participant identity')
            day = scan_date(cell(raw, 'MRI_STUDY_DATE', columns))
            source_phase = cell(raw, 'SEARCH_PHASE', columns)
            has_phase = any(k in raw for k in (columns.get('SEARCH_PHASE'), *ALIASES['SEARCH_PHASE']))
            row_phase = phase(source_phase) if source_phase else ''
            if declared_phase and has_phase and row_phase != declared_phase:
                raise ValueError('Declared collection phase contradicts or masks row Phase')
            if not has_phase and not declared_phase:
                raise ValueError('Missing row Phase; a reviewed uniform export requires a phase declaration')
            search_phase = row_phase or declared_phase or ''
            modality = declared_modality or q.get('MODALITY')
            if modality not in {'T1', 'EPI'}:
                raise ValueError('Collection image cannot be classified as T1/EPI; provide separate reviewed collections')
            supplied_uid = cell(raw, 'SERIES_UID', columns)
            reasons, warnings = [], []
            for key, value in [('PTID', ptid), ('MRI_STUDY_DATE', day), ('MODALITY', modality)]:
                if q and q.get(key) != value:
                    reasons.append('collection_source_conflict:' + key)
            if supplied_uid and q.get('SERIES_UID') and supplied_uid != q['SERIES_UID']:
                reasons.append('collection_source_conflict:SERIES_UID')
            if q.get('SOURCE_QC_STATUS') == 'blocked' or truth(q.get('QC_BLOCKED')):
                reasons.append('source_qc_blocked')
            if q.get('QC_STATUS', 'unknown') not in {'pass', 'unknown'}:
                reasons.append('source_quality_not_eligible')
            if not q:
                warnings.append('source_qc_missing')
            if q.get('SOURCE_QC_STATUS') != 'pass':
                warnings.append('source_qc_not_confirmed')
            desc = cell(raw, 'DESCRIPTION', columns)
            category, evidence = series_class(modality, desc, q)
            scanner, scanner_warnings = equipment(raw, columns, cell, q)
            warnings.extend(scanner_warnings)
            if not search_phase:
                warnings.append('row_phase_missing')
            if category != 'target':
                warnings.append(evidence)
            if category == 'non_target':
                reasons.append(evidence)
            protocol_phase = str(q.get('MRI_PROTOCOL_PHASE', '')).replace(' ', '').upper()
            if protocol_phase and protocol_phase != search_phase and {protocol_phase, search_phase} - {'ADNIGO', 'ADNI2', 'ADNIGO/ADNI2'}:
                warnings.append('protocol_search_phase_mismatch')
            row = {'PTID': ptid, 'MRI_STUDY_DATE': day, 'MODALITY': modality,
                   'IMAGE_ID': iid, 'SERIES_UID': supplied_uid or q.get('SERIES_UID', ''),
                   'SEARCH_PHASE': search_phase, 'PHASE_SOURCE': 'row' if has_phase else 'uniform_declaration',
                   'MRI_PROTOCOL_PHASE': protocol_phase, 'SEARCH_DESCRIPTION': desc,
                   'SPINE_SERIES_TYPE': q.get('SPINE_SERIES_TYPE',''), 'SPINE_DESCRIPTION': q.get('SPINE_DESCRIPTION',''),
                   'SERIES_CLASS': category, 'CLASS_REASON': evidence,
                   **{k: q.get(k, '') for k in QC_FIELDS},
                   **scanner, 'ACCELERATION': cell(raw, 'ACCELERATION', columns),
                   'ELIGIBLE': not reasons, 'EXCLUSION_REASONS': ';'.join(reasons),
                   'REVIEW_FLAGS': ';'.join(warnings)}
            row['QC_STATUS'] = q.get('QC_STATUS') or 'unknown'
            if not row['SOURCE_QC_STATUS']:
                row['SOURCE_QC_STATUS'] = 'pending'
            if iid in images and row != images[iid]:
                raise ValueError('Conflicting collection records for the same Image ID; no first-row selection')
            images[iid] = row
            audit.append({'SOURCE_FILE': str(path), 'SOURCE_ROW': number, 'IMAGE_ID': iid,
                          'PTID': ptid, 'MRI_STUDY_DATE': day, 'MODALITY': modality,
                          'VISIT_LABELS': cell(raw, 'VISCODE', columns),
                          'SEARCH_PHASE': search_phase, 'PHASE_SOURCE': row['PHASE_SOURCE'],
                          'SERIES_CLASS': category, 'CLASS_REASON': evidence,
                          'SOURCE_QC_STATUS': row['SOURCE_QC_STATUS'], 'EXCLUSION_REASONS': row['EXCLUSION_REASONS']})
    return sorted(images.values(), key=lambda r: (r['PTID'], r['MRI_STUDY_DATE'], r['MODALITY'], int(r['IMAGE_ID']))), audit


def apply_exclusions(images, path):
    """Known conversion/ST failures require exact image, participant, date and modality."""
    by_id = {r['IMAGE_ID']: r for r in images}
    for item in read(path, ('IMAGE_ID', 'PTID', 'MRI_STUDY_DATE', 'MODALITY', 'REASON', 'CONFIRMED')):
        iid = image_id(item['IMAGE_ID'])
        if not truth(item['CONFIRMED']) or not item['REASON'].strip():
            raise ValueError('Exclusion ledger requires confirmed evidence and a reason')
        if iid not in by_id:
            raise ValueError('Exclusion ledger Image ID is absent from the collection inventory')
        row = by_id[iid]
        if any(row[k] != item[k] for k in ('PTID', 'MRI_STUDY_DATE', 'MODALITY')):
            raise ValueError('Exclusion ledger identity conflict')
        row['ELIGIBLE'] = False
        row['EXCLUSION_REASONS'] = ';'.join(filter(None, [row['EXCLUSION_REASONS'], item['REASON']]))


def classify_download(row):
    """Allow inspection of a positively identified target, never upgrade its source QC."""
    blockers = list(filter(None, row['EXCLUSION_REASONS'].split(';')))
    if row['SERIES_CLASS'] != 'target':
        blockers.append(row['CLASS_REASON'])
    blockers.extend(flag for flag in row['REVIEW_FLAGS'].split(';')
                    if flag.startswith(('scanner_evidence_conflict:', 'invalid_scanner_value:',
                                        'protocol_search_phase_mismatch', 'row_phase_missing')))
    gaps = []
    aggregate = row['SOURCE_QC_STATUS']
    if aggregate == 'pending':
        # Only recognized *absences* may go to local QC. An unexpected supplied
        # grade, ambiguous match or old undifferentiated reason cannot qualify.
        if row['QC_STATUS'] == 'unknown' and row['QC_REASON'] == 'no_matched_quality_record' and not row['QUALITY']:
            gaps.append(row['QC_REASON'])
        elif row['QC_STATUS'] != 'pass' or row['QUALITY'] not in {'1', '2', '3'}:
            blockers.append(row['QC_REASON'] or 'unresolved_series_grade')
        if row['MODALITY'] == 'EPI' and row['NFQ_RAW_QC_STATUS'] != 'pass':
            reason = row['NFQ_RAW_REASON']
            if row['NFQ_RAW_QC_STATUS'] == 'unknown' and reason in {
                    'no_unique_raw_nfq_match', 'raw_overallqc_column_absent', 'raw_overallqc_blank'}:
                gaps.append(reason)
            else:
                blockers.append(reason or 'unresolved_nfq_grade')
        if not gaps:
            blockers.append('source_qc_pending')
    elif aggregate != 'pass':
        blockers.extend(filter(None, ('source_qc_' + aggregate,
                                      row['QC_REASON'] if row['QC_STATUS'] != 'pass' else '',
                                      row['NFQ_RAW_REASON'] if row['NFQ_RAW_QC_STATUS'] != 'pass' else '')))
    row['DOWNLOAD_TIER'] = 'held' if blockers else 'for_qc_review' if gaps else 'source_qc_pass'
    row['DOWNLOAD_ELIGIBLE'] = not blockers
    row['DOWNLOAD_REASONS'] = ';'.join(dict.fromkeys(blockers + gaps)) or 'target_exact_identity_and_source_qc_pass'


def selected_pairs(epis, row_audit):
    visits = defaultdict(set)
    for source in row_audit:
        labels = json.loads(source['VISIT_LABELS'])
        label = labels.get('Visit') or labels.get('VISCODE2') or labels.get('VISCODE')
        if not label and labels:
            label = next(iter(labels.values()))  # An explicitly mapped collection column.
        if label:
            visits[source['IMAGE_ID']].add(label)

    def visit(iid):
        labels = sorted(visits[iid])
        if len(labels) > 1:
            return json.dumps(labels, ensure_ascii=False)
        return labels[0] if labels else ''

    pairs = []
    for epi in epis:
        if epi['PAIRING_REVIEW_REQUIRED']:
            continue
        ptid, eid, tid = epi['PTID'], epi['EPI_IMAGE_ID'], epi['PROPOSED_T1_IMAGE_ID']
        pairs.append(dict(subject_id=ptid, bids_subject_id='sub-' + ptid.replace('_', ''),
                          bids_session_id=pair_session_id(eid, tid), epi_image_id='I' + eid,
                          t1_image_id='I' + tid, epi_date=epi['MRI_STUDY_DATE'], t1_date=epi['PROPOSED_T1_DATE'],
                          interval_days=epi['SIGNED_T1_MINUS_EPI_DAYS'], epi_visit=visit(eid), t1_visit=visit(tid)))
    return pairs


@contextmanager
def lock_directory(path):
    import fcntl
    fd = os.open(path, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def publish_bundle(stage, out, metadata, paths):
    if metadata == out:
        if out.is_dir():
            # A numbered study keeps its QC inputs beside the published selection.
            # Publish the receipt last so a reader never sees a partial selection.
            published = []
            try:
                for key in [*(k for k in NAMES if k != 'receipt' and (stage / NAMES[k]).is_file()), 'receipt']:
                    path = out / NAMES[key]
                    os.link(stage / path.name, path)
                    published.append(path)
            except BaseException:
                for path in published:
                    path.unlink()
                raise
            return
        stage.rename(out)
        return
    # The two metadata files can reside on a different filesystem from the receipt.
    metadata.mkdir(parents=True, exist_ok=True)
    keys = ('selected_subjects', 'mapping')
    with TemporaryDirectory(dir=metadata, prefix='.selection-') as tmp:
        for key in keys:
            source = stage / NAMES[key]
            dest = Path(tmp) / NAMES[key]
            shutil.copyfile(source, dest)
            source.unlink()
        with lock_directory(metadata):
            missing = []
            for key in keys:
                dest = paths[key]
                source = Path(tmp) / NAMES[key]
                if dest.is_symlink() or dest.exists():
                    if dest.is_symlink() or not dest.is_file() or sha(dest) != sha(source):
                        raise ValueError(f'Selection metadata already differs at {dest}')
                else:
                    missing.append((source, dest))
            # A retry can reuse complete files from a run interrupted before the receipt.
            published = []
            try:
                for source, dest in missing:
                    source.rename(dest)
                    published.append(dest)
                stage.rename(out)
            except BaseException:
                for path in published:
                    path.unlink()
                raise


def run(config, *, metadata_dir=None, progress=None, stage_output=False):
    config = Path(config).resolve()
    cfg = json.loads(config.read_text())
    if set(cfg) - {'collections', 'source_qc', 'output_dir', 'metadata_dir', 'policy', 'confirmed_exclusions'}:
        raise ValueError('Unsupported selection configuration key')
    collections = cfg['collections']
    if not isinstance(collections, list) or not collections:
        raise ValueError('Provide at least one explicit collection export')
    for entry in collections:
        if set(entry) - {'path', 'phase', 'modality', 'columns'}:
            raise ValueError('Unsupported collection configuration key')
        if not Path(entry['path']).is_absolute():
            raise ValueError('Collection paths must be absolute')
    qdir = Path(cfg['source_qc']).resolve()
    inputs = {'config': config, 'source_qc_receipt': qdir / 'artifact.json', 'source_qc': qdir / 'image_qc.tsv'}
    inputs.update({f'collection_{i}': Path(c['path']).resolve() for i, c in enumerate(collections)})
    if cfg.get('confirmed_exclusions'):
        inputs['confirmed_exclusions'] = Path(cfg['confirmed_exclusions']).resolve()
    if stage_output:
        out = Path(cfg['output_dir'])
        if (out.resolve() != out or out.name != '2.selected-data' or config != out / 'selection.json'
                or qdir != out / 'source-qc' or metadata_dir or cfg.get('metadata_dir')
                or {p.name for p in out.iterdir()} != {'source-qc', 'selection.json'}):
            raise ValueError('Choose a fresh selection folder with only its verified QC inputs.')
        new_output(out / NAMES['receipt'], inputs.values())
        if any(p.is_relative_to(out) for p in inputs.values() if p != config and not p.is_relative_to(qdir)):
            raise ValueError('Selection inputs overlap the output folder.')
    else:
        out = new_output(cfg['output_dir'], inputs.values())
    metadata = Path(metadata_dir or cfg.get('metadata_dir') or out).resolve()
    metadata_keys = ('selected_subjects', 'mapping')
    if metadata != out and metadata.is_relative_to(out):
        raise ValueError('Use a metadata directory outside the selection audit directory')
    if metadata == REPO or REPO in metadata.parents or metadata in REPO.parents:
        raise ValueError('Selection metadata must be outside the repository')
    paths = {key: (metadata if key in metadata_keys else out) / name for key, name in NAMES.items()}
    if any(paths[k] == out or paths[k] in out.parents for k in metadata_keys):
        raise ValueError('Selection metadata file paths overlap the audit directory')
    if any(paths[k].resolve() in inputs.values() for k in metadata_keys):
        raise ValueError('Selection metadata and input files must be disjoint')
    hashes = snapshot(inputs.values())
    quality = load_quality(qdir)
    images, row_audit = normalize_collections(collections, quality)
    if 'confirmed_exclusions' in inputs:
        apply_exclusions(images, inputs['confirmed_exclusions'])
    for row in images:
        classify_download(row)
    policy = pairing.load_policy(cfg.get('policy'))
    options = {'progress': progress} if progress is not None else {}
    pool, links, epis = pairing.build_pairs(images, policy, **options)
    pairs = selected_pairs(epis, row_audit)
    selected_ids = {row[key] for row in pairs for key in ('epi_image_id', 't1_image_id')}
    for row in images:
        row['PAIR_SELECTED'] = 'I' + row['IMAGE_ID'] in selected_ids
    summary = {'images': len(images), 'collection_rows': len(row_audit), 'epi_images': len(epis),
               'selected_pairs': len(pairs),
               'selected_participants': len({r['subject_id'] for r in pairs}),
               'download_by_modality': dict(Counter(r['MODALITY'] for r in images if r['PAIR_SELECTED'])),
               'download_tiers': dict(Counter(r['DOWNLOAD_TIER'] for r in images)),
               'series_class': dict(Counter(r['SERIES_CLASS'] for r in images)),
               'participants': len({r['PTID'] for r in epis}),
               'pairing_status': dict(Counter(r['T1_PAIRING_STATUS'] for r in epis)),
               'preprocessing_ready': 0, 'analysis_ready': 0,
               'scope': 'Source metadata and T1 reference proposals; clinical, physical and final imaging QC remain separate'}
    unchanged(hashes)
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent, prefix='.selection-') as tmp:
        stage = Path(tmp) / 'images'
        stage.mkdir()
        write(stage / NAMES['candidates'], images)
        write(stage / NAMES['rows'], row_audit)
        write(stage / NAMES['pool'], pool, list(pool[0]) if pool else ['IMAGE_ID', 'REFERENCE_ELIGIBLE'])
        write(stage / NAMES['links'], links, list(links[0]) if links else ['EPI_KEY', 'T1_IMAGE_ID'])
        write(stage / NAMES['epi'], epis, pairing.EPI_FIELDS)
        write(stage / NAMES['review'], [r for r in epis if truth(r['PAIRING_REVIEW_REQUIRED'])], pairing.EPI_FIELDS)
        for key, data in [('policy', policy), ('summary', summary)]:
            (stage / NAMES[key]).write_text(json.dumps(data, indent=2) + '\n')
        write(stage / NAMES['mapping'], pairs, MAPPING_FIELDS)
        if not stage_output:
            selected_fields = ('subject_id', 'epi_image_id', 't1_image_id', 'epi_date', 't1_date')
            write(stage / NAMES['selected_subjects'], [{k: p[k] for k in selected_fields} for p in pairs], selected_fields)
        (stage / NAMES['download']).write_text(''.join('I' + r['IMAGE_ID'] + '\n' for r in images if r['PAIR_SELECTED']))
        pending_fields = ['IMAGE_ID', 'PTID', 'MRI_STUDY_DATE', 'MODALITY', 'SEARCH_PHASE', 'MRI_PROTOCOL_PHASE',
                          'DOWNLOAD_TIER', 'DOWNLOAD_REASONS', 'SOURCE_QC_STATUS', 'QC_REASON', 'QC_SOURCE_ROWS',
                          'NFQ_RAW_REASON', 'NFQ_RAW_SOURCE_ROWS']
        write(stage / NAMES['pending_download'], [{k: r[k] for k in pending_fields} for r in images
                                                if r['DOWNLOAD_TIER'] == 'for_qc_review'], pending_fields)
        unchanged(hashes)
        receipt = {'kind': VERSION, 'created_utc': datetime.now(timezone.utc).isoformat(),
                   'inputs': {k: {'path': str(p), 'sha256': hashes[str(p)]} for k, p in inputs.items()},
                   'outputs': {k: {'path': str(paths[k]), 'sha256': sha(stage / name)}
                               for k, name in NAMES.items() if k != 'receipt' and (stage / name).is_file()},
                   'implementation_sha256': {**{name: sha(Path(__file__).with_name(name)) for name in ('_01_04_select_images.py', '_01_07_pair_scans.py', '_01_06_series_evidence.py')},
                                             '_scan_contract.py': sha(Path(_selection_identity.__file__)),
                                             '../_scanner_evidence.py': sha(Path(__file__).resolve().parents[3] / 'support/pipeline/_scanner_evidence.py')},
                   'analysis_ready': False, 'summary': summary}
        (stage / NAMES['receipt']).write_text(json.dumps(receipt, indent=2) + '\n')
        publish_bundle(stage, out, metadata, paths)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.config), indent=2))
    except (ValueError, KeyError, OSError) as exc:
        parser.exit(1, str(exc) + '\n')


if __name__ == '__main__':
    main()
