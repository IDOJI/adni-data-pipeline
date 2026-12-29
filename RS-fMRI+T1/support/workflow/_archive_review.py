"""Read-only handoff from completed Image ID studies to joint Step 7 review."""
from importlib import import_module
from pathlib import Path
from copy import copy
import json
import re

from support.workflow._archive_files import checked, digest, encoded, require
from support.pipeline._shared import read


def capture(folder, people, shared, datasets, prepared):
    """Check native receipts on the source host before recording portable evidence."""
    from support.start import _imaging as imaging
    xcpd = import_module('🔴05-postprocessing-XCP-D.code.xcpd_integrated_qc._04_01_seeded_xcpd')

    app = xcpd.Pipeline.completed_study(folder / 'xcpd.json')
    identities = imaging.qc_pairs(folder, app)
    checks = imaging.phase_checks(folder, identities)
    if not checks:
        return
    _, plans = imaging.cohort_inputs(folder)
    bound = {p['epi_image_id']: p for p in plans}
    excluded = {'root', 'work_root', 'repo', 'fmriprep_root', 'templateflow', 'license', 'resources',
                '_config_id', 'run_id', 'mriqc_flags_file'}
    shared.meta['policy'] = {k: v for k, v in app.cfg.items() if k not in excluded}
    shared.meta['policy']['resources'] = {'omp_nthreads': app.cfg['resources']['omp_nthreads']}
    for pair, (sub, ses) in identities.items():
        subject = pair.parent.name
        data = people[subject].meta
        epi, t1, phase = checks[sub, ses]
        require(sub == data['bids_subject'] and ses == 'ses-' + pair.name, 'Unexpected processed identity.')
        plan = bound[epi]
        raw_hashes = {}
        for role in ('epi', 't1'):
            scan = plan[role]
            require(Path(scan['BIDS_ROOT']).resolve() == datasets[subject].resolve(),
                    'Use --bids with the dataset recorded in the preprocessing binding.')
            image = Path(scan['BIDS_NIFTI_PATH'])
            raw = Path(str(image).removesuffix('.gz')).with_suffix('.json')
            effective, before, after = prepared.get(raw, (raw, scan['JSON_SHA256'], scan['JSON_SHA256']))
            require(effective == Path(scan['BIDS_JSON_PATH']) and after == scan['JSON_SHA256'],
                    'BOLD or T1w sidecar differs from the verified preparation.')
            for path, expected in ((image, scan['NIFTI_SHA256']), (raw, before)):
                raw_hashes['bids/' + str(path.relative_to(scan['BIDS_ROOT']))] = expected
        people[subject].expected.update(raw_hashes)
        stage = app.stage_dir(pair)
        ready = xcpd.load(stage / 'archive_ready.json')
        require(ready['config_id'] == app.config_id and ready['status'] == 'postprocessing_complete_final_QC_pending'
                and ready['subject'] == sub[4:] and ready['evidence'], 'Invalid completion receipt.')
        check_evidence(pair, ready)
        source = xcpd.load(stage / 'pre_qc.json')
        require(source['config_id'] == app.config_id and source['rows'], 'Unexpected pre-QC configuration.')
        rows = app.merge(source['rows'])
        fields = (*xcpd.KEYS, 'pre_xcpd_qc_status', 'xcpd_status', 'xcpd_attempt', 'functional_outputs_valid')
        require(ready['runs'] == [{k: row.get(k) for k in fields} for row in rows], 'Changed XCP-D runs.')
        for row in rows:
            require((row['sub'], row['ses'], str(row['epi_image_id']), str(row['mt1_image_id'])) ==
                    (sub, ses, epi, t1), 'Processed run does not match phase evidence.')
            app.verify_final_output_files(row)
        record = next(r for r in data['pairs'] if r['bids_session_id'] == ses)
        record.update(phase, status='QC pending')
        data['status'] = 'QC pending'
        data['seed'] = app.cfg['random_seed']
        data['review'].append(dict(pair=pair.name, source_config_id=app.config_id, phase=phase, raw=raw_hashes,
                                   epi=epi, t1=t1, receipt_sha256=digest(stage / 'archive_ready.json')))


def check_evidence(pair, ready):
    for relative, expected in ready['evidence'].items():
        path = pair / checked(relative)
        require(path.resolve().is_relative_to(pair.resolve()) and digest(path) == expected,
                f'Changed completion evidence: {relative}')


def publish(root, groups, subjects):
    """Keep historical or incomplete archives available without inventing processing receipts."""
    policies = [shared.get('policy') if shared else None for shared, _ in groups]
    known = [p for p in policies if p]
    require(all(p == known[0] for p in known), 'Cannot pool different processing or QC policies.')
    if not all(policies):
        return 'storage_only'
    records = {}
    for subject, data in subjects.items():
        for item in data['review']:
            name = item['pair']
            require(re.fullmatch(r'EPII\d+T1I\d+', name) and name == f"EPII{item['epi']}T1I{item['t1']}",
                    'Invalid published Image ID session.')
            rel = f'results/{subject}/{name}'
            require(rel not in records, 'Duplicate reviewed pair.')
            records[rel] = item
    require(records and set(records) == {p.parent.relative_to(root / '03-imaging').as_posix()
            for p in (root / '03-imaging/results').glob('*/*/pair_metadata.json')}, 'Incomplete review inventory.')
    review = dict(policy=policies[0], pairs=records, mapping=digest(root / 'metadata/bids_session_mapping.tsv'))
    path = root / '03-imaging/merged-review.json'
    path.write_bytes(encoded(review))
    return 'pending_review'


def open_review(folder, xcpd):
    """Validate the relocated records and use the existing IQM and inclusion algorithms."""
    from support.start._study import PIPELINE
    from support.pipeline._session_mapping import mapped_scan

    root = folder.parent
    receipt = json.loads((root / 'metadata/archive-merge.json').read_text())
    require(receipt['imaging_review'] == 'pending_review', 'Storage-only archive. Use completed study sets for Step 7.')
    path = folder / 'merged-review.json'
    require(digest(path) == receipt['review_sha256'], 'Merged review evidence changed.')
    review = json.loads(path.read_text())
    mapping = merged_mapping(root, review)
    xcpd.validate_qc_policy(review['policy'])
    origins = {item['source_config_id'] for item in review['pairs'].values()}
    config_id = next(iter(origins)) if len(origins) == 1 else 'merged-' + digest(path)[:16]
    require(re.fullmatch(r'[\w.-]+', config_id) and config_id not in ('.', '..'), 'Invalid review identity.')
    pairs, phases, stages = {}, {}, {}
    snapshots = folder / 'merged-inputs' / config_id
    for name, expected in receipt['files'].items():
        if name.startswith('archive-records/') and '/evidence/02-bids/binding/metadata/' in name:
            path = root / checked(name)
            require(path.resolve() == path and digest(path) == expected, 'Archived preparation evidence changed.')
        if name.startswith('03-imaging/results/') and (
                name.endswith('/pair_metadata.json') or ('/mriqc/' in name and name.endswith('.json'))):
            require(digest(root / checked(name)) == expected, 'Archived acquisition or MRIQC data changed.')
    # Build paths only after the staged merge has reached its final location.
    from support.start._study import settings
    for rel, item in review['pairs'].items():
        pair = folder / checked(rel)
        source_id = item['source_config_id']
        require(re.fullmatch(r'[\w.-]+', source_id) and source_id not in ('.', '..'), 'Invalid source configuration ID.')
        stage = pair / 's10' / source_id
        require(digest(stage / 'archive_ready.json') == item['receipt_sha256'], 'Completion receipt changed.')
        ready = xcpd.load(stage / 'archive_ready.json')
        check_evidence(pair, ready)
        meta = xcpd.load(pair / 'pair_metadata.json')
        sub, ses = 'sub-' + meta['subject'], 'ses-' + meta['execution_session_label']
        require(pair.name == meta['pair_id'] == item['pair'] and pair.parent.name == meta['ptid']
                and str(meta['epi_image_id']) == item['epi'] and str(meta['mt1_image_id']) == item['t1'],
                'Merged participant identity mismatch.')
        mapped_scan(mapping, sub, ses, item['epi'], meta['epi_date'], t1_id=item['t1'], t1_date=meta['mt1_date'])
        require(len(item['raw']) == 4, 'Incomplete raw binding.')
        for name, expected in item['raw'].items():
            require(name.startswith(f'bids/{sub}/{ses}/') and digest(root / checked(name)) == expected,
                    'Bound BIDS input changed.')
        phases[sub, ses] = item['epi'], item['t1'], item['phase']
        pairs[pair] = sub, ses
        stages[pair] = stage
        pre = xcpd.load(stage / 'pre_qc.json')
        require(pre['config_id'] == source_id and ready['config_id'] == source_id, 'Inconsistent source configuration.')
        rows = []
        for row in pre['rows']:
            require((row['sub'], row['ses'], row['config_id']) == (sub, ses, source_id), 'Run identity changed.')
            rows.append(dict(row, source_pair=str(pair), source_config_id=source_id, config_id=config_id))
        (snapshots / rel).mkdir(parents=True, exist_ok=True)
        settings(snapshots / rel / 'pre_qc.json', dict(rows=rows, config_id=config_id))

    class JointReview(xcpd.Pipeline):
        def pairs(self):
            return list(pairs)

        def stage_dir(self, pair):
            return snapshots / pair.relative_to(folder)

        def attempt_root(self, row):
            return stages[Path(row['source_pair'])] / 'runs' / xcpd.run_key(row)

        def merge(self, rows):
            merged = super().merge(rows)
            for row in merged:
                pair = Path(row['source_pair'])
                stage = stages[pair]
                source_id = stage.name
                require(row['config_id'] in (source_id, self.config_id), 'Different execution configuration.')
                row.update(config_id=self.config_id, source_config_id=source_id)
                for k in ('fmriprep_report', 'xcpd_report', 'executive_summary', 'source_confounds_file', 'source_bold_file'):
                    if not row.get(k):
                        continue
                    name = str(row[k])
                    if '/s10/' in name:
                        row[k] = str(pair / 's10' / checked(name.rsplit('/s10/', 1)[1]))
                    elif '/fmriprep/' in name:
                        row[k] = str(pair / 'fmriprep' / checked(name.rsplit('/fmriprep/', 1)[1]))
            return merged

        def verify_final_output_files(self, row):
            original = copy(self)
            original.config_id = row['source_config_id']
            xcpd.Pipeline.verify_final_output_files(original, row)

    app = JointReview.__new__(JointReview)
    app.root, app.config_id = folder, config_id
    app.cfg = dict(review['policy'], repo=str(PIPELINE))
    app.hub = folder / 'postprocessing' / config_id
    app.hub.mkdir(parents=True, exist_ok=True)
    return app, pairs, phases


def merged_mapping(root, review=None):
    if review is None:
        path = root / '03-imaging/merged-review.json'
        receipt = json.loads((root / 'metadata/archive-merge.json').read_text())
        require(digest(path) == receipt['review_sha256'], 'Merged review evidence changed.')
        review = json.loads(path.read_text())
    mapping = root / 'metadata/bids_session_mapping.tsv'
    require(digest(mapping) == review['mapping'], 'Merged session mapping changed.')
    return {(r['bids_subject_id'], r['bids_session_id']): r for r in read(mapping)}
