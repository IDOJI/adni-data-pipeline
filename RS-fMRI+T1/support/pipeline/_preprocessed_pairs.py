"""Verify the preprocessing records consumed by postprocessing and cohort comparisons."""
import json
from pathlib import Path

import yaml

from support.pipeline import _completed_pair as continuation
from support.pipeline import _preprocessing_inputs as inputs
from support.pipeline._completed_pair import FIELDS, paths_for, verify_completed_pair
from support.pipeline._session_mapping import archive_id, execution_session, verified_pair_dates
from support.pipeline._shared import read_json, resident_sha, sha
from support.start import _subject_outputs
from support.start._step_paths import processing_study
from support.start._derivatives import publish as publish_derivatives, raw_reference
from support.start._imaging import case_path, cohort_inputs, intake_status
from support.start._study import existing

PINNED_IMAGES = read_json(Path(__file__).resolve().parents[1] / 'config/preprocessing_images.json')


def _verify_inputs(plan, runtime, paths, *, isolated=False):
    # Old receipts can describe archived sessions without a resident runtime.
    root = runtime / 'bids'
    if root.exists() or 'BIDS_NIFTI_PATH' in plan['epi']:
        actual = {p for p in root.glob('sub-*/ses-*/*/*') if p.name.endswith(('.nii', '.nii.gz', '.json'))}
        if actual != set(paths.values()):
            raise ValueError('Extra or missing BIDS images would bypass the exact T1 pairing')
        for key, path in paths.items():
            role, field = FIELDS[key]
            if path.resolve() != path or resident_sha(path) != plan[role][field]:
                raise ValueError('Isolated inputs differ from the verified EPI and T1.')
            source = plan[role].get('BIDS_' + field.removesuffix('_SHA256') + '_PATH')
            if source and not isolated and resident_sha(source) != plan[role][field]:
                raise ValueError('Verified source BIDS changed after binding.')


def pair_link(folder, plan):
    return folder / 'results' / plan['ptid'] / archive_id(plan, verified_pair_dates(plan))


def case_evidence(folder, receipt, plan, prep, compare_runtime, *, recorded_digest=None):
    case = case_path(folder, plan)
    runtime = case / 'pair/processing'
    cfg_path = case / 'pair/verified-config.yaml'
    cfg = yaml.safe_load(existing(cfg_path).read_text())
    if (cfg_path.resolve() != cfg_path or cfg.get('epi_key') != plan['epi_key'] or cfg.get('binding_receipt_sha256') != (recorded_digest or sha(receipt))
            or cfg.get('binding_receipt') != str(receipt) or cfg.get('runtime') != str(runtime)
            or case.resolve() != case or any(cfg.get(k) != v for k, v in prep.items())):
        raise ValueError(f'Preprocessing configuration differs from the bound acquisition: {case}')
    session = execution_session(plan, cfg)
    expected = (plan['subject'], session, plan['ptid'], plan['epi_image_id'], plan['t1_image_id'])
    runs = cfg.get('runs', [])
    if (len(runs) != 1 or tuple(str(runs[0].get(k)) for k in
            ('subject', 'session', 'ptid', 'bold_image_id', 't1_image_id')) != expected):
        raise ValueError(f'Preprocessing case identity differs: {cfg_path}')
    eligible, intake = intake_status(case, plan, session)
    link = pair_link(folder, plan)
    evidence = dict(epi_key=plan['epi_key'], epi_image_id=plan['epi_image_id'], t1_image_id=plan['t1_image_id'],
                    subject=plan['subject'], session=session, ptid=plan['ptid'], date=plan['date'],
                    config_sha256=sha(cfg_path), intake_sha256=sha(intake), status='held')
    if (cfg.get('slice_timing_correction', 'on') != prep.get('slice_timing_correction', 'on')
            or ('sdc' in plan and plan.get('slice_timing_correction', 'on') != cfg.get('slice_timing_correction', 'on'))):
        raise ValueError(f'Slice timing correction differs from the input list: {cfg_path}')
    if 'epi_correction' in prep:
        expected_sdc = plan.get('sdc', 'syn' if prep['epi_correction'] == 'on' else 'none')
        if runs[0].get('sdc') != expected_sdc:
            raise ValueError(f'EPI correction differs from the input list: {cfg_path}')
        evidence['sdc'] = expected_sdc
    if not eligible:
        if link.exists() or link.is_symlink():
            raise ValueError(f'An intake-held acquisition has a published archive: {link}')
        return evidence
    target = case / 'results' / link.parent.name / link.name
    if not link.is_symlink() or link.resolve() != target or (case / 'runs' / plan['subject']).resolve() != runtime:
        raise ValueError(f'Missing or redirected fMRIPrep archive: {link}')
    if (target / 'pair_metadata.json').is_symlink() or intake.resolve() != intake:
        raise ValueError(f'Redirected preprocessing evidence: {link}')
    meta = verify_completed_pair(case, target)
    if (meta['ptid'], meta['execution_session_label'], str(meta['epi_image_id']), str(meta['mt1_image_id']),
            meta['epi_date'], meta['mt1_date']) != (
            plan['ptid'], session, plan['epi_image_id'], plan['t1_image_id'], *verified_pair_dates(plan)):
        raise ValueError(f'Published EPI/T1 identity differs: {link}')
    paths = paths_for(cfg, cfg['runs'][0])
    _verify_inputs(plan, runtime, paths, isolated=recorded_digest is not None)
    records, artifacts = {}, {}
    for stage, image in PINNED_IMAGES.items():
        record_path, record = continuation.latest(runtime, plan['subject'], stage)
        if (not continuation.completed(record) or record_path.resolve() != record_path
                or record_path.with_name('runner_source.py').is_symlink()
                or record['config'] != cfg or record['image']['resolved'] != image
                or sha(record_path.with_name('runner_source.py')) != record['runner_sha256']):
            raise ValueError(f'Invalid {stage} execution evidence for {link}')
        continuation.check_record(record, paths, plan, runtime / 'bids', config=cfg)
        continuation.output_evidence(runtime, plan['subject'], stage)
        description = record['input_before'].get('dataset_description.json')
        if description and sha(runtime / 'bids/dataset_description.json') != description:
            raise ValueError('Runtime BIDS dataset description changed.')
        records[stage] = {'record': str(record_path), 'sha256': sha(record_path)}
        if (target / stage).resolve() != target / stage:
            raise ValueError(f'Redirected derivative directory: {target / stage}')
        published = [path for path in (target / stage).rglob('*') if path.is_file()]
        files = [p for p in published if p.name != '.DS_Store' and not p.name.startswith('._')]
        sizes = [dict(files=len(paths), bytes=sum(p.stat().st_size for p in paths)) for paths in (files, published)]
        if not files or meta['output_inventory'][stage] not in sizes:
            raise ValueError(f'Published {stage} inventory differs from the completed runtime: {link}')
        for path in files:
            if not path.resolve().is_relative_to(target / stage):
                raise ValueError(f'Redirected derivative file: {path}')
            relative = path.relative_to(target)
            artifacts[str(relative)] = sha(path)
        if compare_runtime:
            source_root = runtime / 'derivatives'
            originals = {str(p.relative_to(source_root)): sha(p) for p in (source_root / stage).rglob('*')
                         if p.is_file() and p.name != '.DS_Store' and not p.name.startswith('._')}
            if originals != {str(p.relative_to(target)): artifacts[str(p.relative_to(target))] for p in files}:
                raise ValueError(f'Published {stage} outputs differ from the completed runtime: {link}')
    evidence.update(status='published', pair=str(link), metadata_sha256=sha(target / 'pair_metadata.json'),
                    executions=records, artifacts_sha256=artifacts)
    return evidence


def handoff_evidence(folder, *, persist=False, sealed=False):
    """Verify every bound case before allowing XCP-D to consume the published derivatives."""
    # At publication verify the original sources. Step 5 can replay the same
    # checks against Step 4B's isolated BIDS copies and signed-off input hashes.
    snapshot = folder / 'verified-inputs.json'
    scoped = folder.parent.name == '.execution'
    recorded_digest = None
    if sealed and scoped:
        _subject_outputs.verified_subjects(folder)
        cohort = read_json(folder / 'cohort.json')
        receipt = Path(cohort['receipt'])
        recorded_digest = cohort['sha256']
        plans = read_json(snapshot)['plans']
        if (not recorded_digest or not plans or [p['epi_key'] for p in plans] != cohort['epi_keys']
                or any(p['ptid'] != folder.parents[1].name for p in plans)):
            raise ValueError('Participant input evidence differs from the completed cohort.')
    else:
        receipt, plans = cohort_inputs(folder)
        if scoped and persist:
            from support.start._study import settings
            settings(snapshot, dict(plans=plans))
    prep_path = existing(folder / 'preprocessing.yaml')
    prep = yaml.safe_load(prep_path.read_text())
    output = folder / 'preprocessed-pairs.json'
    if output.resolve() != output:
        raise ValueError(f'Redirected preprocessing receipt: {output}')
    cases = [case_evidence(folder, receipt, plan, prep, compare_runtime=not output.exists(),
                           recorded_digest=recorded_digest) for plan in plans]
    pairs = sorted(item['pair'] for item in cases if item['status'] == 'published')
    actual = sorted(str(p) for p in (folder / 'results').glob('*/*') if p.is_symlink() or p.is_dir())
    if pairs != actual:
        raise ValueError('Published archive entries differ from the bound cohort.')
    result = dict(schema=1, cohort_sha256=sha(folder / 'cohort.json'), preprocessing_sha256=sha(prep_path),
                  binding_receipt=str(receipt), binding_sha256=recorded_digest or sha(receipt), acquisitions=cases, pairs=pairs)
    record = {} if recorded_digest and receipt != folder / inputs.MANIFEST else read_json(receipt)
    if record.get('version') == inputs.VERSION:
        result['skipped'] = record['skipped']
        result['epi_correction'] = record['epi_correction']
        if 'slice_timing_correction' in record:
            result['slice_timing_correction'] = record['slice_timing_correction']
    if pairs and plans[0].get('session_scheme') == 'image_ids':
        sources = [('sub-' + item['subject'], 'ses-' + item['session'], Path(item['pair']) / 'fmriprep',
                    {name.removeprefix('fmriprep/'): digest for name, digest in item['artifacts_sha256'].items()
                     if name.startswith('fmriprep/')}) for item in cases if item['status'] == 'published']
        completed_keys = {item['epi_key'] for item in cases if item['status'] == 'published'}
        raw = raw_reference(folder, [p for p in plans if p['epi_key'] in completed_keys], persist=persist)
        result['fmriprep_root'] = str(publish_derivatives(processing_study(folder), 'fmriprep', sources, folder=folder, persist=persist,
                                      dataset_links={'raw': raw, 'templateflow': prep.get('source_templateflow')}))
    if output.exists():
        if json.loads(output.read_text()) != result:
            raise ValueError(f'Preprocessing evidence changed since completion: {output}')
    _subject_outputs.preprocessing(folder, result, prep, persist=persist)
    return result


def verified_handoff(folder):
    """Read a finished cohort without scheduling, publishing or repairing a run."""
    output = folder / 'preprocessed-pairs.json'
    if not output.is_file():
        raise ValueError(f'Missing {output}. Complete Step 4B before postprocessing.')
    result = handoff_evidence(folder, persist=False, sealed=True)
    if 'fmriprep_root' in result and (not Path(result['fmriprep_root']).is_dir()
                                     or not (folder / 'fmriprep-publication.json').is_file()):
        raise ValueError('Missing fMRIPrep derivative dataset. Complete Step 4B first.')
    return result
