"""Check the published pair identity and the two completed preprocessing receipts."""
import json
from pathlib import Path
import re

from support.pipeline._session_mapping import execution_session
from support.pipeline._shared import read_json


FIELDS = {'bold': ('epi', 'NIFTI_SHA256'), 'bold_json': ('epi', 'JSON_SHA256'),
          't1w': ('t1', 'NIFTI_SHA256'), 't1w_json': ('t1', 'JSON_SHA256')}


def paths_for(cfg, case):
    folder = Path(cfg["runtime"]).resolve() / "bids" / f"sub-{case['subject']}" / f"ses-{case['session']}"
    prefix = f"sub-{case['subject']}_ses-{case['session']}"
    return {"bold": folder / "func" / f"{prefix}_task-rest_bold.nii.gz",
            "bold_json": folder / "func" / f"{prefix}_task-rest_bold.json",
            "t1w": folder / "anat" / f"{prefix}_T1w.nii.gz",
            "t1w_json": folder / "anat" / f"{prefix}_T1w.json"}


def latest(runtime, subject, stage):
    paths = sorted((Path(runtime) / 'logs').glob(f'*_{stage}_sub-{subject}_ses-*/run.json'))
    return (paths[-1], read_json(paths[-1])) if paths else (None, None)


def completed(record):
    return bool(record and record.get('status') == 'execution_completed_QC_required'
                and record.get('exit_code') == 0 and record.get('input_unchanged') is True)


def check_record(record, paths, plan, runtime, *, config=None):
    """Prove pair identity from recorded inputs, independently of visit labels."""
    case = record['case']
    if case.get('ptid') != plan['ptid'] or str(case.get('bold_image_id')) != plan['epi_image_id']:
        raise ValueError('Recorded execution belongs to a different EPI')
    recorded_config = record.get('config') or {}
    if config is not None and 'execution_session_scheme' in config and recorded_config != config:
        raise ValueError('Recorded execution configuration differs from the prepared pair')
    if 'execution_session_scheme' in recorded_config and case.get('session') != execution_session(plan, recorded_config):
        raise ValueError('Recorded execution belongs to a different BIDS session')
    before = record.get('input_before', {})
    expected = {str(p.resolve().relative_to(Path(runtime).resolve())): plan[FIELDS[k][0]][FIELDS[k][1]] for k, p in paths.items()}
    if any(before.get(k) != v for k, v in expected.items()):
        raise ValueError('Recorded EPI/T1 input fingerprints differ')
    if completed(record) and (record.get('input_after') != before):
        raise ValueError('Completed execution lacks matching final input evidence')


def output_evidence(runtime, subject, stage):
    root = Path(runtime) / 'derivatives' / stage
    patterns = (['**/*_T1w.json', '**/*_bold.json', '*_T1w.html', '*_bold.html']
                if stage == 'mriqc' else
                ['**/*desc-preproc_bold.nii.gz', '**/*desc-confounds_timeseries.tsv',
                 '**/*desc-preproc_T1w.nii.gz', f'sub-{subject}.html'])
    evidence = []
    for pattern in patterns:
        matches = sorted(p for p in root.glob(pattern) if p.is_file() and p.stat().st_size > 0)
        if not matches:
            raise ValueError('Completed execution is missing required output: ' + pattern)
        evidence.extend({'path': str(p), 'bytes': p.stat().st_size} for p in matches)
    return evidence


def latest_stage(root,subject,stage):
    _, record = latest(Path(root) / 'runs' / subject, subject, stage)
    if record is None:
        raise ValueError('Missing stage execution record')
    return record


def verify_completed_pair(root,source,active=()):
    root,source=Path(root),Path(source)
    meta=json.loads((source/'pair_metadata.json').read_text());sub=meta['subject']
    if not re.fullmatch(r'\d{3}_S_\d{4,}',meta['ptid']):
        raise ValueError('Invalid pair identity')
    expected_subject = meta['ptid'].replace('_', '')
    if meta.get('session_scheme') == 'image_ids':
        ids = [str(meta.get(k, '')) for k in ('epi_image_id', 'mt1_image_id')]
        if not all(re.fullmatch(r'0|[1-9][0-9]*', image) for image in ids):
            raise ValueError('Invalid pair Image IDs')
        expected_pair = f'EPII{ids[0]}T1I{ids[1]}'
        if meta['pair_id'] != expected_pair or meta['execution_session_label'] != expected_pair:
            raise ValueError('Pair identity differs from Image IDs')
    else:
        expected_subject = 'ADNI' + expected_subject
        if not re.fullmatch(r'EPI_\d{8}_MT1_\d{8}',meta['pair_id']):
            raise ValueError('Invalid pair identity')
    if sub!=expected_subject or source!=root/'results'/meta['ptid']/meta['pair_id']:
        raise ValueError('Source path is not the exact registered pair')
    if sub in active:raise ValueError('Subject still has an active container')
    if meta.get('delivery_status')!='processing_complete_QC_pending':raise ValueError('Pair is not published complete')
    if source.name!=meta['pair_id'] or source.parent.name!=meta['ptid']:raise ValueError('Pair path/identity mismatch')
    for stage in ['mriqc','fmriprep']:
        record=latest_stage(root,sub,stage)
        if not completed(record):raise ValueError('Both stages must be complete with unchanged inputs')
        expected=meta['execution_identity'][stage]
        for key in ['started_at','runner_sha256','image']:
            if record.get(key)!=expected.get(key):raise ValueError('Published execution identity mismatch')
    return meta
