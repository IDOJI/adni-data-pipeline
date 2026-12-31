"""Measure paired differences in Step 8 exports without fitting ComBat or changing QC."""
from importlib import import_module
from pathlib import Path
from collections import Counter
import json
import math

import numpy as np
from scipy.stats import t
import yaml

from support.pipeline._shared import read, sha, snapshot, write
from support.start._step_paths import postprocessing_pair, processing_path, processing_subject, processing_subjects, step_path
from support.workflow._pairing_cohort import ARMS, bold_signature, selection_path, selection_digest
from support.pipeline import _scan_contract as _selection_identity
image_id = _selection_identity.image_id
pair_session_id = _selection_identity.pair_session_id
scan_date = _selection_identity.scan_date
from support.pipeline import _bound_plans as binding
from support.pipeline._xcpd_contract import read_xcp_tsv
from support.pipeline._xcpd_review import XcpdReview
_analysis_tables = import_module('🔴08-export.code._05_01_analysis_tables')
canonical_roi = _analysis_tables.canonical_roi
read_tsv = _analysis_tables.read_tsv
verify_hashes = _analysis_tables.verify_hashes
_connectome = import_module('🔴09-harmonization.code.fc_harmonization._07_02_connectome')
ATLAS = _connectome.ATLAS
N_ROI = _connectome.N_ROI
UPPER = _connectome.UPPER
require = _connectome.require
from support.pipeline._preprocessed_pairs import verified_handoff
from support.start._study import template
processing_time = import_module('support.workflow._00_12_processing_time')


def paired_difference(ref, alt):
    if ref['bold_hash'] != alt['bold_hash']:
        return 'different_bold'
    if ref.get('t1_hash') and ref['t1_hash'] == alt.get('t1_hash'):
        return 'identical_t1_payload'
    if ref['profile'] != alt['profile']:
        return 'different_processing_profile'
    if ref['labels'] != alt['labels']:
        return 'different_roi_order'
    if ref['frames'] != alt['frames']:
        return 'different_retained_frames'
    a, b = ref['edges'], alt['edges']
    require(a.shape == b.shape == (N_ROI * (N_ROI - 1) // 2,), 'unexpected_edge_count')
    require(np.isfinite(a).all() and np.isfinite(b).all(), 'nonfinite_edge')
    return dict(mae=float(np.abs(a-b).mean()),
                correlation=float(np.corrcoef(a, b)[0, 1]) if a.std() and b.std() else None)


def estimate(values, half_width=None):
    n = len(values)
    result = dict(n=n, mean=float(np.mean(values)) if n else None, ci95=None)
    if half_width is not None:
        result.update(target_half_width=half_width, estimated_complete_pairs=None)
    if n >= 2:
        sd = float(np.std(values, ddof=1))
        margin = float(t.ppf(.975, n-1)) * sd / math.sqrt(n)
        result.update(sd=sd, ci95=[result['mean']-margin, result['mean']+margin])
        if sd > 0 and half_width is not None:
            result['estimated_complete_pairs'] = max(2, math.ceil((1.96 * sd / half_width)**2))
    return result


def verified_exports(study, inputs, planned=None):
    scoped = processing_subjects(study, 'Step04B')
    if not scoped:
        return _verified_exports(study, inputs, planned)
    from support.workflow._archive_review import subject_review

    processed = processing_subjects(study, 'Step05')
    review_id = subject_review(study)[0].config_id if processed else None
    exports = {}
    for ptid in scoped:
        with processing_subject(ptid):
            records = _verified_exports(study, inputs, planned, review_id=review_id)
            require(not (exports.keys() & records.keys()), 'repeated_pilot_acquisition')
            exports.update(records)
    return exports


def _verified_exports(study, inputs, planned=None, *, review_id=None):
    folder = processing_path(study, 'Step04B')
    post = processing_path(study, 'Step05')
    processed = post / 'processed-pairs.json'
    handoff_path = folder / 'preprocessed-pairs.json'
    if not processed.exists() and not handoff_path.exists():
        return {}
    prep_path = folder / 'preprocessing.yaml'
    inputs.update(snapshot([folder / 'cohort.json', prep_path, handoff_path]))
    handoff = verified_handoff(folder)
    bound = Path(handoff['binding_receipt'])
    inputs.update(snapshot([bound]))
    proof = binding.proof_files(bound)
    require(selection_digest(proof) == sha(selection_path(study)),
            'different_experimental_selection')
    exports, published = {}, []
    seen = set()
    for acq in handoff['acquisitions']:
        p = binding.verify_plan(bound, acq['epi_key'])
        eid = p['epi_image_id']
        require(eid not in seen, 'repeated_pilot_acquisition')
        seen.add(eid)
        if planned is not None:
            require(planned.get(eid) == (p['ptid'], p['date'], p['t1_image_id'], p['t1_date']),
                    'different_planned_pair')
        if acq['status'] == 'held':
            exports[eid] = dict(status='intake_held')
        else:
            require(acq['status'] == 'published', 'unknown_intake_state')
            published.append((acq, p))
            exports[eid] = dict(status='awaiting_postprocessing')
    if not processed.exists():
        return exports
    config_path = post / 'xcpd.json'
    inputs.update(snapshot([processed, config_path]))
    completed = json.loads(processed.read_text())
    require(handoff['pairs'] == completed['pairs'], 'processed_pairs_changed')
    app = XcpdReview.completed_study(config_path)
    inputs.update(snapshot([app.hub / 'configuration.json']))
    prep = yaml.safe_load(prep_path.read_text())
    config = json.loads(config_path.read_text())
    for current, expected in ((prep, template('local_batch.seeded.example.json')['preprocessing_template']),
                              (config, template('xcpd_linc.seeded.example.json'))):
        for k, v in expected.items():
            if k not in {'root', 'work_root', 'source_templateflow', 'templateflow', 'freesurfer_license',
                         'license', 'resources', 'repo'}:
                require(current[k] == v, 'incompatible_seeded_profile_' + k)
    cid = completed['config_id']
    require(cid == app.config_id and Path(cid).name == cid and cid not in {'', '.', '..'}, 'unsafe_config_id')
    config = {k: v for k, v in config.items() if k not in {'root', 'work_root', 'preprocessing_root', 'fmriprep_root', 'license'}}
    config['preprocessing'] = {k: v for k, v in prep.items() if k not in {'work_root', 'freesurfer_license'}}
    for acq, p in published:
        eid, tid = p['epi_image_id'], p['t1_image_id']
        pair = Path(acq['pair']).resolve()
        review_id = review_id or cid
        path = step_path(study, 'Step08') / 'analysis' / review_id / 'tsv' / pair.parent.name / pair.name
        if not path.exists():
            exports[eid] = dict(status='awaiting_export')
            continue
        require(path.resolve() == path, 'redirected_step8_export')
        manifest = path / 'manifest.json'
        inputs.update(snapshot([manifest]))
        proof = json.loads(manifest.read_text())
        require(proof['format'] == 'tsv' and proof['config_id'] == cid and proof['schema'] == 1
                and proof.get('approval', {}).get('review') == review_id,
                'step8_export_identity')
        verify_hashes(pair, proof['sources_sha256'], post=postprocessing_pair(post, pair))
        verify_hashes(path, proof['outputs_sha256'])
        require('scans.tsv' in proof['outputs_sha256'], 'unverified_scan_index')
        inputs[str(path / 'scans.tsv')] = proof['outputs_sha256']['scans.tsv']
        scan, = read(path / 'scans.tsv')
        require(scan.get('final_qc_status') == 'include' and scan.get('inclusion_status') == 'eligible',
                'missing_export_approval')
        require((scan['ptid'], image_id(scan['epi_image_id']), image_id(scan['mt1_image_id']),
                scan_date(scan['epi_date']), scan_date(scan['mt1_date']), scan['ses'], scan['config_id']) ==
                (p['ptid'], eid, tid, p['date'], p['t1_date'], pair_session_id(eid, tid), cid),
                'different_exported_scan')
        if scan['xcpd_status'] != 'success':
            require(scan['xcpd_status'] in {'skipped_pre_qc_fail', 'skipped_insufficient_time'}, 'unknown_xcpd_state')
            exports[eid] = dict(status=scan['xcpd_status'])
            continue
        run = path / scan['run_dir']
        require(run.parent == path and run.name not in {'', '.', '..'}, 'invalid_run_directory')
        required = ('volume_qc.tsv', 'run_qc.tsv', f'atlas-{ATLAS}/roi_features.tsv', f'atlas-{ATLAS}/fc.tsv')
        for name in required:
            relative = (run / name).relative_to(path).as_posix()
            inputs[str(run / name)] = proof['outputs_sha256'][relative]
        if scan['xcpd_qc_status'] == 'fail':
            exports[eid] = dict(status='xcpd_qc_failed')
            continue
        require(scan['xcpd_qc_status'] in {'pass', 'review_required'}, 'unknown_xcpd_qc_status')
        source_fc = [digest for name, digest in proof['sources_sha256'].items()
                     if name.endswith(f'_atlas-{ATLAS}_stat-pearsoncorrelation_relmat.tsv')]
        require(source_fc == [inputs[str(run / f'atlas-{ATLAS}/fc.tsv')]], 'different_source_fc')
        profile = dict(config, processing_commit=scan['processing_commit'])
        bold = bold_signature(p)
        exports[eid] = scan_result(run, scan, profile, bold)
        exports[eid]['t1_hash'] = p['t1']['NIFTI_SHA256']
    return exports


def scan_result(run, scan, profile, bold):
    base = run / ('atlas-' + ATLAS)
    matrix = read_tsv(base / 'fc.tsv', labelled_rows=True)
    labels = list(matrix.columns[1:])
    roi = read(base / 'roi_features.tsv', ('name', 'coverage', 'matrix_position_1based'))
    require(len(set(labels)) == N_ROI and labels == matrix.iloc[:, 0].tolist() == [r['name'] for r in roi]
            and [int(r['matrix_position_1based']) for r in roi] == list(range(1, N_ROI+1)), 'invalid_roi_axis')
    labels = [canonical_roi(label) for label in labels]
    require(len(set(labels)) == N_ROI, 'ambiguous_roi_axis')
    cov = np.array([float(r['coverage']) if r['coverage'] not in {'', 'n/a', 'NA'} else np.nan for r in roi])
    if not np.isfinite(cov).all() or np.any(cov < profile['min_coverage']) or np.any(cov > 1):
        return dict(status='insufficient_coverage')
    fc = matrix.iloc[:, 1:].to_numpy(dtype=float)
    if not np.isfinite(fc).all():
        return dict(status='nonfinite_fc')
    require(np.allclose(fc, fc.T, atol=1e-7, rtol=0) and np.allclose(np.diag(fc), 1, atol=1e-7, rtol=0)
            and np.all(np.abs(fc[UPPER]) <= 1), 'invalid_fc')
    volumes = read(run / 'volume_qc.tsv', ['volume_1based', 'is_retained'])
    n, tr = int(scan['n_original_volumes']), float(scan['tr'])
    require([int(v['volume_1based']) for v in volumes] == list(range(1, n+1)) and
            all(v['is_retained'] in {'True', 'False'} for v in volumes), 'invalid_volume_index')
    kept = tuple(int(v['volume_1based']) for v in volumes if v['is_retained'] == 'True')
    duration = len(kept)*tr
    require(len(kept) == int(scan['n_remaining_volumes']) and np.isfinite(tr) and tr > 0 and
            math.isclose(duration, float(scan['remaining_duration_sec']), abs_tol=1e-4), 'inconsistent_duration')
    if duration < profile['min_time']:
        return dict(status='insufficient_duration')
    qc, = read_xcp_tsv(run / 'run_qc.tsv').to_dict('records')
    dice, fd, dvars = [float(qc[name]) for name in ('coreg_dice', 'mean_fd', 'mean_dvars_final')]
    require(np.isfinite([dice, fd, dvars]).all() and 0 <= dice <= 1 and fd >= 0 and dvars >= 0, 'invalid_qc')
    return dict(status='computed', labels=labels, edges=fc[UPPER], frames=(n, tr, kept),
                profile=profile, bold_hash=bold, dice=dice, mean_fd=fd, dvars=dvars,
                min_coverage=float(cov.min()), duration_sec=duration, xcpd_qc=scan['xcpd_qc_status'])


def timing(case, inputs):
    if not case.is_dir():
        return None
    files, _ = processing_time.discover([case])
    inputs.update(snapshot(files))
    rows = [processing_time.normalize(json.loads(f.read_text()), f) for f in files]
    measured = processing_time.summarize([r for r in rows if r])
    return measured['stage_seconds_sum'] if measured['all_three_stages_observed'] else None


def evaluate(args, out, inputs, plan, ratings):
    exports = {arm: verified_exports(args.plan / arm, inputs, {
        r['epi_image_id']: (r['ptid'], r['epi_date'], r[arm], r[arm+'_date']) for r in plan
    }) for arm in ARMS}
    failures = {}
    keys = {(r['ptid'], arm, r['epi_image_id'], r[arm]) for r in plan for arm in ARMS}
    if args.failures:
        for r in read(args.failures, ['ptid', 'arm', 'epi_image_id', 't1_image_id', 'evidence']):
            key = (r['ptid'], r['arm'], image_id(r['epi_image_id']), image_id(r['t1_image_id']))
            require(key in keys and key not in failures and r['evidence'].strip(), 'invalid_failure_record')
            failures[key] = r['evidence']
    results, attempts = [], []
    for p in plan:
        ptid, eid = p['ptid'], p['epi_image_id']
        data = {}
        for arm in ARMS:
            record = exports[arm].get(eid)
            failure = (ptid, arm, eid, p[arm]) in failures
            if failure:
                require(not record or record['status'] in {'awaiting_postprocessing', 'awaiting_export'},
                        'failure_conflicts_with_export')
                record = dict(status='failed')
            scoped = processing_subjects(args.plan / arm, 'Step04B')
            folder = scoped.get(ptid) if scoped else processing_path(args.plan / arm, 'Step04B')
            case = (folder or step_path(args.plan / arm, 'Step04B')) / 'cases' / ('I'+eid)
            row = dict(ptid=ptid, arm=arm, epi_image_id=eid, t1_image_id=p[arm],
                       status=record['status'] if record else 'unobserved',
                       registration_review=ratings.get((ptid, arm), 'unverified'), seconds=timing(case, inputs))
            if record and record['status'] == 'computed':
                data[arm] = record
                row.update({k: record[k] for k in ('dice', 'mean_fd', 'dvars', 'min_coverage', 'duration_sec', 'xcpd_qc')})
            attempts.append(row)
        item = dict(ptid=ptid, signed_gap_days=int(p['signed_gap_days']), status='incomplete',
                    reference_dice='', alternative_dice='', mae='', correlation='',
                    both_reviews_pass=all(ratings.get((ptid, a)) == 'pass' for a in ARMS))
        if len(data) == 2:
            diff = paired_difference(data['reference'], data['alternative'])
            item.update(reference_dice=data['reference']['dice'], alternative_dice=data['alternative']['dice'])
            if isinstance(diff, dict):
                item.update(status='comparable', **diff)
            else:
                item['status'] = diff
        results.append(item)
    write(out / 'attempts.tsv', attempts, ['ptid', 'arm', 'epi_image_id', 't1_image_id', 'status',
          'registration_review', 'seconds', 'dice', 'mean_fd', 'dvars', 'min_coverage', 'duration_sec', 'xcpd_qc'])
    write(out / 'paired_metrics.tsv', results)
    valid = [r for r in results if r['status'] == 'comparable']
    counts = Counter(r['status'] for r in attempts)
    attempted = len(attempts)-counts['unobserved']
    costs = [r['seconds'] for r in attempts if r['seconds'] is not None]
    resolved = attempted - counts['awaiting_postprocessing'] - counts['awaiting_export']
    return dict(planned_runs=len(attempts), observed_runs=attempted, run_status=dict(counts),
                resolved_runs=resolved, observed_failure_fraction=counts['failed']/resolved if resolved else None,
                timed_runs=len(costs), mean_processing_seconds=float(np.mean(costs)) if costs else None,
                pair_status=dict(Counter(r['status'] for r in results)),
                paired_dice_change=estimate([r['alternative_dice']-r['reference_dice'] for r in valid]),
                technical_mae=estimate([r['mae'] for r in valid], args.half_width),
                reviewed_mae=estimate([r['mae'] for r in valid if r['both_reviews_pass']], args.half_width))
