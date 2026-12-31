"""Read a single archive-verified XCP-D 4S256 Pearson connectome."""
from pathlib import Path
import json
import re

import numpy as np

from support.pipeline._shared import sha, snapshot
from support.pipeline._session_mapping import mapped_pair, mapped_scan
from support.pipeline._scan_contract import image_id, participant, scan_date
from support.pipeline import _xcpd_contract as s10

ATLAS = '4S256Parcels'
N_ROI = 256
UPPER = np.triu_indices(N_ROI, 1)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_edges(fc_path, coverage_path, threshold):
    fc = s10.read_xcp_tsv(fc_path, index_col=0)
    coverage = s10.read_xcp_tsv(coverage_path, index_col=0)
    labels = list(fc.columns)
    require(len(labels) == N_ROI and list(fc.index) == labels
            and list(coverage.index) == labels and 'coverage' in coverage, 'roi_schema_mismatch')
    cov = coverage['coverage'].to_numpy(dtype=float)
    require(np.all(np.isfinite(cov) & (cov >= threshold) & (cov > 0) & (cov <= 1)),
            'roi_coverage_below_profile_threshold')
    matrix = fc.to_numpy(dtype=float)
    require(np.isfinite(matrix).all() and np.allclose(matrix, matrix.T, atol=1e-7, rtol=0)
            and np.allclose(np.diag(matrix), 1, atol=1e-7, rtol=0), 'invalid_pearson_matrix')
    edges = matrix[UPPER]
    require(np.all(np.abs(edges) < 1), 'undefined_off_diagonal_fisher_z')
    return tuple(labels), edges.copy()


def _check_configuration(cfg, config_id):
    base = {k: v for k, v in cfg.items() if k != '_config_id'}
    require(config_id == cfg['_config_id'] == cfg['run_id'] + '-' + s10.digest(base)[:12],
            'xcpd_configuration_mismatch')


def _portable_policy(cfg):
    """Match the policy recorded at packing, retaining all scientific settings and OMP threads."""
    local = {'root', 'work_root', 'repo', 'preprocessing_root', 'fmriprep_root', 'templateflow', 'license', 'resources',
             '_config_id', 'run_id', 'mriqc_flags_file'}
    policy = {k: v for k, v in cfg.items() if k not in local}
    policy['resources'] = {'omp_nthreads': cfg['resources']['omp_nthreads']}
    return policy


def verified_merged_sources(study, master, rows, config_id, inputs):
    """Prove each original configuration against the joint Step 7 review before selecting FC."""
    from support.pipeline._xcpd_review import validate_qc_policy
    from support.workflow._archive_review import merged_mapping

    from support.start._step_paths import merge_receipt, merged_study, step_path

    final_path = step_path(study, 'Step07') / 'finalization.json'
    study = merged_study(study)
    folder = study / '03-imaging'
    review_path = folder / 'merged-review.json'
    archive_path = merge_receipt(study)
    mapping_path = merge_receipt(study).with_name('bids_session_mapping.tsv')
    paths = (review_path, archive_path, mapping_path, final_path)
    require(all(p.resolve() == p for p in paths), 'Redirected merged review evidence.')
    inputs.update(snapshot(paths))
    final = s10.load(final_path)
    require(Path(final['final_qc']) == master and final['sha256'] == inputs[str(master)],
            'Merged finalization does not identify this QC master.')
    archive = s10.load(archive_path)
    review_hash = inputs[str(review_path)]
    require(archive['imaging_review'] == 'pending_review' and archive['review_sha256'] == review_hash,
            'Missing or changed merged review evidence.')
    review = s10.load(review_path)
    mapping = merged_mapping(study, review)
    require(len(mapping) == archive['pairs'], 'Incomplete merged session mapping.')
    validate_qc_policy(review['policy'])
    origins = {item['source_config_id'] for item in review['pairs'].values()}
    require(origins and all(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', cid) for cid in origins),
            'Invalid merged source configuration ID.')
    expected = next(iter(origins)) if len(origins) == 1 else 'merged-' + review_hash[:16]
    require(config_id == expected, 'Joint QC configuration differs from the merged review.')

    sources, runs = {}, set()
    for rel, item in review['pairs'].items():
        source = item['source_config_id']
        pair = folder / rel
        require(pair.resolve() == pair and pair == folder / 'results' / participant(pair.parent.name) / item['pair']
                and item['pair'] == f"EPII{item['epi']}T1I{item['t1']}", 'Invalid merged pair identity.')
        stage = pair / 's10' / source
        meta_path = pair / 'pair_metadata.json'
        cfg_path, ready_path = stage / 'configuration.json', stage / 'archive_ready.json'
        for path in (meta_path, cfg_path, ready_path):
            expected_hash = archive['files'].get(str(path.relative_to(study)))
            require(path.resolve() == path and sha(path) == expected_hash,
                    'Changed merged archive evidence: ' + path.name)
            inputs[str(path)] = expected_hash
        meta = s10.load(meta_path)
        mapped = mapped_pair(mapping, meta)
        require((meta['ptid'], meta['pair_id'], meta['execution_session_label']) ==
                (pair.parent.name, pair.name, pair.name)
                and mapped['subject_id'] == meta['ptid']
                and (str(meta['epi_image_id']), str(meta['mt1_image_id'])) == (item['epi'], item['t1']),
                'Merged acquisition identity conflict.')
        cfg = s10.load(cfg_path)
        _check_configuration(cfg, source)
        require(s10.digest(_portable_policy(cfg)) == s10.digest(review['policy']),
                'Incompatible merged XCP-D policy.')
        ready = s10.load(ready_path)
        require(inputs[str(ready_path)] == item['receipt_sha256'] and ready['config_id'] == source
                and ready['status'] == 'postprocessing_complete_final_QC_pending'
                and ready['subject'] == meta['subject'], 'Merged completion receipt conflict.')
        require(ready['runs'] and all((r['sub'], r['ses']) == (mapped['bids_subject_id'], mapped['bids_session_id'])
                                      for r in ready['runs']), 'Merged completion run identity conflict.')
        s10.unique(ready['runs'], 'merged completion receipt')
        runs.update(s10.key(r) for r in ready['runs'])
        sources[pair] = source

    rows = [{k: '' if v == 'NA' else v for k, v in row.items()} for row in rows]
    s10.unique(rows, 'merged QC master')
    require({s10.key(row) for row in rows} == runs, 'Merged QC master differs from archived runs.')
    for row in rows:
        mapped_scan(mapping, row['sub'], row['ses'], row['epi_image_id'], row['epi_date'],
                    t1_id=row['mt1_image_id'], t1_date=row['mt1_date'])
        pair = folder / 'results' / row['ptid'] / row['pair_id']
        require(row['ses'] == 'ses-' + pair.name and row['sub'] == 'sub-' + row['ptid'].replace('_', '')
                and row['source_pair'] == str(pair) and row['config_id'] == config_id
                and sources.get(pair) == row['source_config_id'], 'Merged QC source identity conflict.')
    return sources


def archived_edges(qc, scanner, config_id, inputs):
    """Resolve relocated evidence by the run key and attempt in the S10 receipt."""
    pair = Path(scanner.get('pair_dir') or qc['source_pair'])
    require(pair.is_absolute(), 'missing_absolute_pair_path')
    post = pair
    if pair.parents[2].parent.name == '.execution':
        from support.start._step_paths import postprocessing_pair, processing_path, processing_study, processing_subject

        runtime = pair.parents[2]
        with processing_subject(pair.parent.name):
            study = processing_study(runtime)
            require(runtime == processing_path(study, 'Step04B'), 'invalid_preprocessing_runtime')
            post = postprocessing_pair(processing_path(study, 'Step05'), pair)
    stage = post / 's10' / config_id

    def evidence(path, expected=None):
        digest = sha(path)
        if expected is not None:
            require(digest == expected, 'changed_evidence_' + path.name)
        require(inputs.setdefault(str(path.resolve()), digest) == digest, 'changed_evidence_' + path.name)
        return path

    def load(path, expected=None):
        return json.loads(evidence(path, expected).read_text())

    meta = load(pair / 'pair_metadata.json')
    require(participant(meta['ptid']) == participant(qc['ptid']) == participant(meta['subject'])
            and image_id(meta['epi_image_id']) == image_id(qc['epi_image_id'])
            and scan_date(meta['epi_date']) == scan_date(qc['epi_date'])
            and qc['ses'] == 'ses-' + meta['execution_session_label']
            and meta['pair_id'] == qc['pair_id'], 'pair_identity_conflict')
    cfg = load(stage / 'configuration.json')
    _check_configuration(cfg, config_id)
    require(cfg['task'] == 'rest' and not cfg['combine_runs'] and cfg['input_type'] == 'fmriprep'
            and ATLAS in cfg['atlases'] and cfg['expected_rois'][ATLAS] == N_ROI
            and 0 <= cfg['min_coverage'] <= 1, 'incompatible_xcpd_profile')
    receipt = load(stage / 'archive_ready.json')
    require(receipt['config_id'] == config_id and participant(receipt['subject']) == participant(qc['sub']),
            'archive_identity_conflict')
    run = s10.exact_one((r for r in receipt['runs'] if s10.key(r) == s10.key(qc)), 'archived_run')
    require(run['xcpd_status'] == 'success' and run['functional_outputs_valid'] is True,
            'archived_run_incomplete')
    old = Path(run['xcpd_attempt'])
    relative = Path('s10') / config_id / 'runs' / s10.run_key(qc) / old.name
    require(re.fullmatch(r'attempt-[0-9]+', old.name) and old.parts[-5:] == relative.parts
            and Path(qc['xcpd_attempt']).parts[-5:] == relative.parts, 'attempt_identity_conflict')
    attempt = post / relative

    def verified(name):
        return load(attempt / name, receipt['evidence'][str(relative / name)])

    execution = verified('execution.json')
    require(execution['status'] == 'success' and execution['exit_code'] == 0
            and execution['input_unchanged'] is True and execution['config_id'] == config_id
            and s10.key(execution['row']) == s10.key(qc)
            and image_id(execution['row']['epi_image_id']) == image_id(qc['epi_image_id'])
            and participant(execution['row']['ptid']) == participant(qc['ptid'])
            and scan_date(execution['row']['epi_date']) == scan_date(qc['epi_date']), 'execution_identity_conflict')
    validation = verified('output_validation.json')
    require(validation['xcpd_status'] == 'success' and validation['functional_outputs_valid'] is True
            and validation['config_id'] == config_id and s10.key(validation) == s10.key(qc), 'xcpd_validation_failed')
    manifest = verified('output_manifest.json')
    root = attempt / 'derivatives'

    def product(suffix):
        path = s10.file_for(root, qc, '*_atlas-' + ATLAS + suffix)
        return evidence(path, manifest[str(path.relative_to(root))])

    labels, edges = read_edges(product('_stat-pearsoncorrelation_relmat.tsv'),
                               product('_stat-coverage_bold.tsv'), cfg['min_coverage'])
    prep = meta['execution_identity']['fmriprep']
    runner, image = prep['runner_sha256'], prep['image']['resolved']
    require(re.fullmatch(r'[a-f0-9]{64}', runner) and re.search(r'@sha256:[a-f0-9]{64}$', image),
            'unverified_preprocessing_identity')
    return labels, edges, (runner, image, scanner['preprocessing_profile'])
