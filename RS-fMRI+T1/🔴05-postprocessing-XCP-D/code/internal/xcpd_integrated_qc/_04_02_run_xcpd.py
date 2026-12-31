"""Run-level ADNI S8/XCP-D orchestration. No model/API calls or data uploads."""
from __future__ import annotations

from importlib import import_module
import sys
from pathlib import Path
import argparse
import contextlib
import datetime as dt
import fcntl
import importlib.util
import json
import math
import os
import platform
import re
import shlex
import shutil
import subprocess
from threading import Thread
import time
import tomllib

import nibabel as nib
import numpy as np
import pandas as pd

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from support.workflow import _imaging_resources
from support.workflow._compute_slots import PREFIX
from support.pipeline import _completed_pair, _imaging_metrics, _xcpd_contract, _xcpd_review
from support.pipeline._imaging_metrics import parse_euler_from_log, process_confounds
from support.pipeline._xcpd_contract import (
    KEYS, clean, digest, entities, exact_one, file_for, identity, key, load, read_xcp_tsv,
    run_key, same_run, save, sha, table, tsv, unique,
)
from support.pipeline._xcpd_review import (
    DEFAULT_UPSTREAM, MANUAL, PHASE_FIELDS, QC_POLICY, XcpdReview, apply_phase_check, decide_final,
    get_mriqc_flag, phase_decision, run_configuration, strict_flag, validate_qc_policy,
)
from support.workflow._protocol_source import inspect_protocol

ENTITY_NAMES = dict(sub='subject', ses='session', task='task', run='run',
                    acq='acquisition', dir='direction', echo='echo', rec='reconstruction')
LAB_ROOT = Path(__file__).resolve().parents[4]
_processing_time = import_module('support.workflow._00_12_processing_time')
add_timing = _processing_time.add_timing
refresh_safely = _processing_time.refresh_safely


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def input_runs(pair, cfg):
    """Union of confounds and selected-space BOLD detects missing counterparts."""
    root = Path(cfg.get('fmriprep_root') or Path(pair) / 'fmriprep')
    scope = 'sub-*/**/func/'
    if cfg.get('fmriprep_root'):
        meta = load(Path(pair) / 'pair_metadata.json')
        sub, ses = meta['subject'], meta['execution_session_label']
        if not re.fullmatch(r'\d{3}S\d{4,}', sub) or not re.fullmatch(r'EPII\d+T1I\d+', ses):
            raise ValueError('Invalid participant or session in shared fMRIPrep inputs')
        scope = f'sub-{sub}/ses-{ses}/func/'
    confounds = list(root.glob(scope + '*_desc-confounds_timeseries.tsv'))
    extension = '.nii.gz' if cfg['file_format'] == 'nifti' else '.dtseries.nii'
    bolds = [p for p in root.glob(scope + '*bold' + extension)
             if entities(p).get('space') == cfg['space']
             and (cfg['file_format'] != 'nifti' or entities(p).get('res', '') == cfg['resolution'])
             and (cfg['file_format'] != 'cifti' or entities(p).get('den', '') == cfg['density'])
             and entities(p).get('desc', '') in ('preproc', '')]
    groups = {}
    for category, files in [('confounds', confounds), ('bold', bolds)]:
        for p in files:
            if cfg.get('task') and entities(p).get('task') != cfg['task']:
                continue
            row = identity(p)
            group = groups.setdefault(key(row), {**row, 'bold': [], 'confounds': []})
            group[category].append(p)
    if not groups:
        raise ValueError('No matching BOLD/confounds runs; cannot invent a run')
    return list(groups.values())


def dummy_scan_evidence(frame, configured):
    """Match XCP-D auto semantics and never retain a detected initial transient."""
    columns = [c for c in frame if c.startswith('non_steady_state_outlier')]
    flagged = np.zeros(len(frame), dtype=bool)
    if columns:
        values = frame[columns].apply(pd.to_numeric, errors='raise').to_numpy(dtype=float)
        if not np.isfinite(values).all() or not np.isin(values, [0, 1]).all():
            raise ValueError('Non-steady-state flags must be finite and binary')
        flagged = values.any(axis=1)
    indices = np.flatnonzero(flagged)
    inferred = int(indices[-1] + 1) if len(indices) else 0
    if configured == 'auto':
        count = inferred
    elif type(configured) is int and configured >= 0:
        count = configured
    else:
        raise ValueError('dummy_scans must be auto or a nonnegative integer')
    if not len(frame) or count >= len(frame):
        raise ValueError('Dummy removal leaves no usable frames')
    if count < inferred:
        raise ValueError('Configured dummy removal retains detected non-steady-state frames; use auto or a sufficient explicit count')
    return {'dummy_scan_policy': configured, 'expected_dummy_volumes': count,
            'detected_nonsteady_volumes': int(flagged.sum()),
            'inferred_initial_dummy_volumes': inferred,
            'nonsteady_columns': columns}


def decide_pre(row, cfg):
    if row.get('validation_errors'):
        return 'missing_or_invalid', False, row['validation_errors']
    fail = []
    if row['mean_fd'] > cfg['pre_mean_fd_threshold']:
        fail.append('mean_fd_above_threshold')
    if row.get('fd_over_threshold_proportion', row['fd_over_0p5_proportion']) > cfg['pre_fd_proportion_threshold']:
        fail.append('fd_proportion_above_threshold')
    if row.get('mriqc_exclude_flag') == 1:
        fail.append('mriqc_excluded')
    if row.get('euler_qc_flag') == 1:
        fail.append('euler_excluded')
    if fail:
        return 'fail', False, ';'.join(fail)
    if row.get('mriqc_flag_status') == 'missing_metric' or row.get('avg_euler') is None:
        return 'missing_metrics', False, 'required_QC_missing'
    if row.get('euler_qc_flag') is None or row.get('mriqc_exclude_flag') is None:
        return 'review_required', cfg['allow_deferred_cohort_candidates'], 'cohort_euler_and_or_mriqc_pending'
    return 'pass', True, ''


def inspect_run(group, pair, cfg, config_id, s8dir):
    row = {k: group[k] for k in KEYS}
    meta = load(Path(pair) / 'pair_metadata.json')
    row.update({k: meta[k] for k in ('ptid', 'pair_id', 'epi_date', 'mt1_date', 'epi_image_id', 'mt1_image_id')})
    row.update(config_id=config_id, pipeline_version=cfg['pipeline_version'], site=meta['ptid'][:3],
               source_pair=str(pair), euler_qc_flag=None, mriqc_exclude_flag=None, avg_euler=None,
               mriqc_flag_status='cohort_pending', validation_errors='', final_qc_status='pending_review', final_include=None)
    inputs = []
    try:
        if row['sub'] != 'sub-' + meta['subject'] or row['ses'] != 'ses-' + meta['execution_session_label']:
            raise ValueError('Pair metadata and run identity disagree')
        bold = exact_one(group['bold'], 'Selected-space BOLD')
        conf = exact_one(group['confounds'], 'Confounds TSV')
        row['source_bold_file'] = str(bold)
        row['source_confounds_file'] = str(conf)
        root = Path(cfg.get('fmriprep_root') or Path(pair) / 'fmriprep')
        if cfg.get('fmriprep_root'):
            row['fmriprep_root'] = str(root)
        desc = root / 'dataset_description.json'
        dd = load(desc)
        row['fmriprep_version'] = next((x.get('Version') for x in dd.get('GeneratedBy', []) if x.get('Name', '').lower() == 'fmriprep'), None)
        if not row['fmriprep_version']:
            raise ValueError('fMRIPrep dataset description/version missing')
        boldjson = bold.with_name(bold.name.replace('.nii.gz', '.json').replace('.dtseries.nii', '.json'))
        cj = conf.with_suffix('.json')
        bm = load(boldjson); load(cj)
        img = nib.load(bold)
        if cfg['file_format'] == 'nifti':
            if len(img.shape) != 4:
                raise ValueError('BOLD must have four dimensions')
            nt = img.shape[3]
            prefix = bold.name.removesuffix('_desc-preproc_bold.nii.gz')
            mask = bold.with_name(prefix + '_desc-brain_mask.nii.gz')
            ref = bold.with_name(prefix + '_boldref.nii.gz')
            for p in (mask, ref):
                ni = nib.load(p)
                if ni.shape != img.shape[:3] or not np.allclose(ni.affine, img.affine):
                    raise ValueError('BOLD reference/mask geometry mismatch')
            inputs += [mask, ref]
        else:
            if not isinstance(img, nib.Cifti2Image) or len(img.shape) != 2:
                raise ValueError('Expected CIFTI dense timeseries')
            nt = img.shape[0]
        tr = float(bm['RepetitionTime'])
        if tr <= 0 or not math.isfinite(tr):
            raise ValueError('Invalid TR')
        df = pd.read_csv(conf, sep='\t')
        if len(df) != nt:
            raise ValueError('Confounds and BOLD length differ')
        row.update(dummy_scan_evidence(df, cfg['dummy_scans']))
        fd = pd.to_numeric(df['framewise_displacement'], errors='raise')
        if not np.isfinite(fd.iloc[1:]).all() or fd.iloc[1:].lt(0).any():
            raise ValueError('Missing/nonfinite FD beyond first undefined frame')
        if pd.notna(fd.iloc[0]) and (not math.isfinite(fd.iloc[0]) or fd.iloc[0] < 0):
            raise ValueError('Invalid first FD')
        dvcol = 'std_dvars' if 'std_dvars' in df else 'dvars'
        if dvcol not in df or not np.isfinite(df[dvcol].iloc[1:]).all():
            raise ValueError('Required DVARS missing/nonfinite')
        if cfg['nuisance_regressors'] == '36P':
            base = ['trans_x', 'trans_y', 'trans_z', 'rot_x', 'rot_y', 'rot_z', 'global_signal', 'white_matter', 'csf']
            for col in [b + s for b in base for s in ('', '_derivative1', '_power2', '_derivative1_power2')]:
                if col not in df or not np.isfinite(df[col].iloc[1:]).all():
                    raise ValueError('36P confound missing/nonfinite: ' + col)
        motion, series = process_confounds(str(conf), cfg['pre_fd_threshold'])
        for k in KEYS:
            series[k] = row[k]
        row.update(n_original_volumes=int(nt), tr=tr, mean_fd=motion['mean_fd_p'],
                   median_fd=motion['median_fd_p'], max_fd=motion['max_fd_p'],
                   fd_over_0p5_proportion=float((fd.fillna(0)>0.5).mean()), fd_over_threshold_proportion=motion['prop_fd_p_over_thresh'], n_fd_over_threshold=motion['n_fd_p_over_thresh'],
                   pre_fd_threshold=cfg['pre_fd_threshold'], mean_dvars=motion['mean_dvars'])
        series.to_csv(s8dir / (run_key(row) + '_motion_timeseries.tsv'), sep='\t', index=False, na_rep='NA')
        anat = bold.parent.parent / 'anat'
        stem = row['sub'] + ('_' + row['ses'] if row['ses'] else '')
        required_anat = [anat / (stem + s) for s in ['_desc-preproc_T1w.nii.gz', '_desc-brain_mask.nii.gz', '_dseg.nii.gz']]
        volspace = 'MNI152NLin6Asym' if cfg['file_format'] == 'cifti' else cfg['space']
        required_anat += [anat / (stem + '_from-' + a + '_to-' + b + '_mode-image_xfm.h5') for a, b in [('T1w', volspace), (volspace, 'T1w')]]
        required_anat += [exact_one(anat.glob(stem + '_space-' + volspace + '*_desc-brain_mask.nii.gz'), 'Standard anatomical mask')]
        for p in required_anat:
            if not p.is_file() or p.stat().st_size == 0:
                raise ValueError('Required anatomical output missing: ' + p.name)
            if p.name.endswith('.nii.gz'):
                nib.load(p)
        inputs += required_anat
        fs = root / 'sourcedata/freesurfer' / stem
        log = fs / 'scripts/recon-all.log'
        if not log.is_file():
            raise ValueError('Sessionwise FreeSurfer log missing')
        lh, rh = parse_euler_from_log(str(log))
        if lh is None or rh is None or not np.isfinite([lh, rh]).all():
            raise ValueError('Euler missing; no silent fallback/pass')
        row.update(lh_euler=lh, rh_euler=rh, avg_euler=(lh + rh) / 2, freesurfer_subject=stem)
        fsver = fs / 'scripts/build-stamp.txt'
        row['freesurfer_version'] = fsver.read_text().strip() if fsver.is_file() else 'NA'
        iqmp = exact_one([p for p in (Path(pair) / 'mriqc').glob('sub-*/**/func/*bold.json') if same_run(p, row)], 'MRIQC BOLD IQM')
        iqm = load(iqmp)
        if not all(isinstance(iqm.get(k), (int, float)) and math.isfinite(iqm[k]) for k in ('fd_mean', 'tsnr')):
            raise ValueError('Required MRIQC numerical IQMs missing')
        row['mriqc_version'] = iqm.get('provenance', {}).get('version', 'NA')
        row['scanner_vendor'] = iqm.get('bids_meta', {}).get('Manufacturer', 'unknown')
        row.update({ 'mriqc_' + k: v for k, v in iqm.items() if isinstance(v, (int, float)) })
        row['mriqc_exclude_flag'], row['mriqc_flag_status'] = get_mriqc_flag(row, cfg)
        for flag in ('exclude_mriqc', 'excluded_any', 'qc_status_any'):
            if flag in iqm:
                known = strict_flag(iqm[flag])
                if known is None:
                    raise ValueError('MRIQC embedded QC flag invalid')
                embedded_complete = str(iqm.get('qc_metrics_complete', True)).strip().lower() in ('1', '1.0', 'true', 'yes')
                if known == 1 or (row['mriqc_exclude_flag'] is None and not cfg.get('mriqc_flags_file') and embedded_complete):
                    row['mriqc_exclude_flag'] = known
                    row['mriqc_flag_status'] = 'available'
        report_root = root / 'logs/reports' / row['sub'] / row['ses'] if cfg.get('fmriprep_root') else root
        report = report_root / (row['sub'] + '.html')
        if not report.is_file():
            raise ValueError('fMRIPrep HTML report missing')
        row['fmriprep_report'] = str(report)
        inputs += [bold, conf, boldjson, cj, desc, log, iqmp, report]
        row['input_files'] = {str(p): sha(p) for p in inputs}
    except (ValueError, KeyError, OSError, TypeError) as exc:
        row['validation_errors'] = str(exc)
    status, candidate, reason = decide_pre(row, cfg)
    row.update(pre_xcpd_qc_status=status, candidate=candidate, pre_xcpd_reason=reason)
    return row


def bids_filter(row, cfg):
    q = {ENTITY_NAMES[k]: (str(row[k]).removeprefix(k + '-') if k in ('sub', 'ses', 'task', 'run') else row[k]) or None for k in KEYS}
    # XCP-D supplies subject separately to layout.get; repeating it is an error.
    q.pop('subject')
    q.update(space=cfg['space'], desc='preproc' if cfg['file_format'] == 'nifti' else None)
    q['res' if cfg['file_format'] == 'nifti' else 'den'] = cfg['resolution'] if cfg['file_format'] == 'nifti' else cfg['density']
    return {'bold': q, 'atlas': {'template': cfg['space']}}


def xcp_args(cfg, row):
    args = ['/input', '/job/derivatives', 'participant', '--mode', cfg['mode'], '--input-type', cfg['input_type'],
            '--participant-label', row['sub'].removeprefix('sub-'), '--task-id', row['task'].removeprefix('task-'),
            '--bids-filter-file', '/job/bids_filter.json', '--file-format', cfg['file_format'],
            '--combine-runs', 'n', '--output-type', 'censored', '--output-layout', 'bids',
            '--fd-thresh', str(cfg['fd_threshold']), '--min-time', str(cfg['min_time']),
            '--atlases', *cfg['atlases'], '--nuisance-regressors', cfg['nuisance_regressors'],
            '--dummy-scans', str(cfg['dummy_scans']), '--smoothing', str(cfg['smoothing']),
            '--despike', 'y' if cfg['despike'] else 'n', '--motion-filter-type', cfg['motion_filter_type'],
            '--head-radius', str(cfg['head_radius']), '--censor-between', str(cfg['censor_between']),
            '--lower-bpf', str(cfg['lower_bpf']), '--upper-bpf', str(cfg['upper_bpf']), '--bpf-order', str(cfg['bpf_order']),
            '--min-coverage', str(cfg['min_coverage']), '--linc-qc', 'y' if cfg['linc_qc'] else 'n',
            '--abcc-qc', 'y' if cfg['abcc_qc'] else 'n', '--output-run-wise-correlations', 'y',
            '--report-output-level', 'root', '--random-seed', str(cfg['random_seed']),
            '--nprocs', str(cfg['resources']['cpus']), '--omp-nthreads', str(cfg['resources']['omp_nthreads']),
            '--mem-mb', str(cfg['resources']['mem_mb']), '--fs-license-file', '/license.txt',
            '--work-dir', '/job/work', '--stop-on-first-crash', '--notrack']
    if row['ses']:
        args += ['--session-id', row['ses'].removeprefix('ses-')]
    if not cfg['bandpass']:
        args += ['--disable-bandpass-filter']
    return args


def attempt_work(cfg, row, attempt):
    if cfg.get('work_root'):
        return Path(cfg['work_root']) / cfg['_config_id'] / row['sub'] / row['ses'] / run_key(row) / attempt.name
    return attempt / 'work'


def command(cfg, row, attempt, name, create=True):
    cache = Path(cfg['root']) / 'postprocessing/cache' / name
    cache.mkdir(parents=True, exist_ok=True)
    input_root = Path(cfg.get('fmriprep_root') or Path(row['source_pair']) / 'fmriprep')
    input_mount = ['-v', str(input_root.resolve()) + ':/input:ro']
    if (input_root / 'logs/reports').is_dir():
        # The report mirrors contain BIDS-named copies that PyBIDS also indexes.
        input_mount += ['--tmpfs', '/input/logs/reports:ro,noexec,nosuid,nodev,size=1m']
    work_mount = []
    if cfg.get('work_root'):
        work = attempt_work(cfg, row, attempt)
        work.mkdir(parents=True, exist_ok=True)
        work_mount = ['-v', str(work.resolve()) + ':/job/work']
    return ['docker', 'create' if create else 'run', '--platform', 'linux/amd64', '--name', name,
            '--label', 'adni.config_id=' + cfg['_config_id'], '--label', 'adni.run_key=' + run_key(row),
            '--cpus', str(cfg['resources']['cpus']), '--memory', cfg['resources']['docker_memory'],
            '-e', 'MPLCONFIGDIR=/cache/matplotlib', '-e', 'TEMPLATEFLOW_HOME=/templateflow',
            '-e', 'OPENBLAS_NUM_THREADS=1', '-e', 'MKL_NUM_THREADS=1',
            '-e', 'OMP_NUM_THREADS=' + str(cfg['resources']['omp_nthreads']),
            '-e', 'ITK_GLOBAL_DEFAULT_NUMBER_OF_THREADS=' + str(cfg['resources']['omp_nthreads']),
            *input_mount,
            '-v', str(attempt.resolve()) + ':/job', *work_mount, '-v', str(cache) + ':/cache',
            '-v', cfg['templateflow'] + ':/templateflow', '-v', cfg['license'] + ':/license.txt:ro',
            '--entrypoint', 'python', cfg['image'], '/job/container_entry.py', *xcp_args(cfg, row)]


def write_s8_tables(rows, directory):
    mapping = {'n_volumes':'n_original_volumes', 'mean_fd_p':'mean_fd', 'median_fd_p':'median_fd',
               'max_fd_p':'max_fd', 'prop_fd_p_over_thresh':'fd_over_0p5_proportion',
               'n_fd_p_over_thresh':'n_fd_over_threshold', 'mean_dvars':'mean_dvars'}
    motion=[{**{k:r[k] for k in KEYS}, **{k:r.get(v) for k,v in mapping.items()}} for r in rows]
    for output,source in zip(motion,rows):output['prop_fd_p_over_thresh']=source.get('fd_over_threshold_proportion',source.get('fd_over_0p5_proportion'))
    tsv(directory / 'motion_summary.tsv', motion)
    eu = {}
    for r in rows:
        eu[(r['sub'],r['ses'])] = {'sub':r['sub'],'ses':r['ses'],'site':r['site'],'fs_subject':r.get('freesurfer_subject'),
                                  'lh_en':r.get('lh_euler'),'rh_en':r.get('rh_euler'),'avg_en':r.get('avg_euler'),
                                  'euler_qc_flag':r.get('euler_qc_flag')}
    tsv(directory / 'euler_summary.tsv', list(eu.values()))


def validate_outputs(attempt, row, cfg, exit_code):
    root = Path(attempt) / 'derivatives'
    out = {k: row[k] for k in KEYS}
    out.update(config_id=cfg['_config_id'], xcpd_fd_threshold=cfg['fd_threshold'],
               xcpd_status='failed' if exit_code else 'partial', xcpd_qc_status='processing_failed',
               functional_outputs_valid=False, roi_coverage_status='unknown', xcpd_errors=[], xcpd_warnings=[])
    if exit_code == 42 and (Path(attempt) / 'duration_gate.json').is_file():
        gate = load(Path(attempt) / 'duration_gate.json')
        if gate['remaining_duration_sec'] >= cfg['min_time'] or gate['fd_threshold'] != cfg['fd_threshold']:
            raise ValueError('Invalid insufficient-duration gate')
        out.update(gate, xcpd_status='skipped_insufficient_time', xcpd_qc_status='fail',
                   xcpd_warnings=['remaining_duration_below_minimum'], xcpd_errors=[])
        return out
    if exit_code:
        out['xcpd_errors'] = [f'exit_code_{exit_code}']
        return out
    try:
        dd = load(root / 'dataset_description.json')
        versions = {g.get('Version') for g in dd.get('GeneratedBy', []) if 'xcp' in g.get('Name', '').lower()}
        if versions != {cfg['xcpd_version']}:
            raise ValueError('XCP-D version missing/mismatched')
        out['xcpd_version'] = next(iter(versions))
        toml_file=exact_one(root.glob('**/xcp_d.toml'),'Actual XCP-D configuration')
        actual=tomllib.loads(toml_file.read_text())
        if cfg.get('seed_policy') == 'fixed-seed-v1':
            observed = actual.get('seeds', {}).get('master')
            out.update(expected_random_seed=cfg['random_seed'], actual_random_seed=observed)
            if type(observed) is not int or observed != cfg['random_seed']:
                raise ValueError(f"XCP-D master seed {observed!r} differs from configured seed {cfg['random_seed']}")
        expected={'mode':cfg['mode'],'file_format':cfg['file_format'],'combine_runs':False,'fd_thresh':cfg['fd_threshold'],
                  'min_time':cfg['min_time'],'bandpass_filter':cfg['bandpass'],'high_pass':cfg['lower_bpf'],'low_pass':cfg['upper_bpf'],
                  'bpf_order':cfg['bpf_order'],'smoothing':cfg['smoothing'],'dummy_scans':cfg['dummy_scans'],'despike':cfg['despike'],
                  'head_radius':cfg['head_radius'],'censor_between':cfg['censor_between'],'min_coverage':cfg['min_coverage'],
                  'linc_qc':cfg['linc_qc'],'abcc_qc':cfg['abcc_qc'],'output_interpolated':False}
        for k,v in expected.items():
            if actual['workflow'].get(k)!=v:raise ValueError('Actual XCP-D option differs: '+k)
        if sorted(actual['execution'].get('atlases',[]))!=sorted(cfg['atlases']):raise ValueError('Actual atlas differs')
        if Path(actual['execution'].get('confounds_config','')).stem!=cfg['nuisance_regressors']:
            raise ValueError('Actual nuisance regression differs')
        out['actual_configuration_file']=str(toml_file)
        ext = '.nii.gz' if cfg['file_format'] == 'nifti' else '.dtseries.nii'
        bold = file_for(root, row, '*_desc-denoised_bold' + ext)
        img = nib.load(bold)
        nout = img.shape[-1] if cfg['file_format'] == 'nifti' else img.shape[0]
        if (cfg['file_format'] == 'nifti' and len(img.shape) != 4) or (cfg['file_format'] == 'cifti' and not isinstance(img, nib.Cifti2Image)):
            raise ValueError('Invalid output image dimensions')
        source=nib.load(row['source_bold_file'])
        if cfg['file_format']=='nifti' and (img.shape[:3]!=source.shape[:3] or not np.allclose(img.affine,source.affine)):
            raise ValueError('Output spatial geometry differs from selected input')
        if cfg['file_format']=='cifti' and img.shape[1]!=source.shape[1]:raise ValueError('Output grayordinate dimension differs')
        # Decompress once; repeated gzip seeks would make validation quadratic in timepoints.
        dense = np.asanyarray(img.dataobj)
        for index in range(nout):
            data = dense[..., index] if cfg['file_format'] == 'nifti' else dense[index, :]
            if not np.isfinite(data).all():
                raise ValueError('Nonfinite denoised BOLD voxel')
        del dense, data
        qcfile = file_for(root, row, '*_desc-linc_qc.tsv')
        qc = read_xcp_tsv(qcfile)
        if len(qc) != 1:
            raise ValueError('LINC QC row count differs from one')
        q = qc.iloc[0].to_dict()
        required = ['mean_fd', 'mean_fd_post_censoring', 'mean_dvars_initial', 'mean_dvars_final',
                    'num_dummy_volumes', 'num_censored_volumes', 'num_retained_volumes', 'coreg_dice', 'norm_dice']
        if any(k not in q or not math.isfinite(float(q[k])) for k in required):
            raise ValueError('Required LINC QC metric missing/nonfinite')
        count_fields = ('num_dummy_volumes', 'num_censored_volumes', 'num_retained_volumes')
        if any(not float(q[k]).is_integer() for k in count_fields):
            raise ValueError('Dummy/censor/retained counts must be integers')
        dummy, censored, retained = [int(q[k]) for k in count_fields]
        source_confounds = pd.read_csv(row['source_confounds_file'], sep='\t')
        if len(source_confounds) != row['n_original_volumes']:
            raise ValueError('Source confounds and original frame count differ')
        dummy_evidence = dummy_scan_evidence(source_confounds, cfg['dummy_scans'])
        if dummy != dummy_evidence['expected_dummy_volumes']:
            raise ValueError('Actual dummy removal differs from source non-steady-state evidence')
        out.update(dummy_evidence)
        if min(dummy, censored, retained) < 0 or dummy + censored + retained != row['n_original_volumes'] or retained != nout:
            raise ValueError('BOLD, dummy/censor/retained counts disagree')
        motion = read_xcp_tsv(file_for(root, row, '*_motion.tsv'))
        censor = read_xcp_tsv(file_for(root, row, '*_outliers.tsv'))
        if len(censor) != retained + censored or len(motion) != len(censor):
            raise ValueError('Motion/censor TSV length mismatch')
        cc = 'framewise_displacement'
        censor_col = 'denoising' if 'denoising' in censor else cc
        if cc not in censor or not censor[cc].isin([0, 1]).all() or not censor[censor_col].isin([0,1]).all() or int(censor[censor_col].sum()) != censored:
            raise ValueError('Censor flags do not match LINC counts')
        if (censor[censor_col] < censor[cc]).any():raise ValueError('Motion outliers missing from denoising mask')
        fdcol = 'framewise_displacement_filtered' if cfg['motion_filter_type'] != 'none' else cc
        if fdcol not in motion or not np.isfinite(motion[fdcol]).all():
            raise ValueError('XCP-D motion FD missing/nonfinite')
        retained_fd = motion.loc[censor[censor_col] == 0, fdcol]
        if (retained_fd > cfg['fd_threshold'] + 1e-7).any():
            raise ValueError('Retained FD exceeds censor threshold')
        duration = retained * row['tr']
        out.update({ 'xcpd_' + k: v for k, v in q.items() })
        out.update(n_original_volumes=row['n_original_volumes'], tr=row['tr'], n_removed_dummy_volumes=dummy,
                   n_censored_volumes=censored, censoring_proportion=censored / (retained + censored),
                   n_remaining_volumes=retained, remaining_duration_sec=duration, denoised_bold=str(bold),
                   xcpd_mean_fd_retained=float(retained_fd.mean()), qc_metric_source=str(qcfile))
        roi_warnings = []
        for atlas in cfg['atlases']:
            ts = read_xcp_tsv(file_for(root, row, '*_atlas-' + atlas + '_stat-mean_timeseries.tsv'))
            fc = read_xcp_tsv(file_for(root, row, '*_atlas-' + atlas + '_stat-pearsoncorrelation_relmat.tsv'), index_col=0)
            coverage = read_xcp_tsv(file_for(root, row, '*_atlas-' + atlas + '_stat-coverage_bold.tsv'), index_col=0)
            n = cfg['expected_rois'][atlas]
            if ts.shape != (retained, n) or fc.shape != (n, n) or len(coverage) != n:
                raise ValueError('ROI timeseries/FC/coverage dimensions mismatch: ' + atlas)
            if list(ts.columns) != list(fc.columns) or list(fc.index) != list(fc.columns) or list(coverage.index) != list(ts.columns):
                raise ValueError('ROI labels/order mismatch: ' + atlas)
            if 'coverage' not in coverage or not np.isfinite(coverage.coverage).all() or not coverage.coverage.between(0, 1).all():
                raise ValueError('Invalid ROI coverage')
            if np.isinf(ts.to_numpy()).any() or np.isinf(fc.to_numpy()).any():
                raise ValueError('Infinite ROI values')
            bad = ts.isna().all(axis=0)
            if int((~bad).sum())<2:raise ValueError('Insufficient usable ROI pairs for connectivity')
            if (ts.isna().any(axis=0) != bad).any():
                raise ValueError('Partially missing ROI timeseries')
            if not np.allclose(fc.to_numpy(), fc.to_numpy().T, equal_nan=True):
                raise ValueError('FC matrix is not symmetric')
            valid_fc = fc.to_numpy()[np.ix_(~bad.to_numpy(), ~bad.to_numpy())]
            if not np.isfinite(valid_fc).all() or (np.abs(valid_fc) > 1.00001).any():
                raise ValueError('Nonfinite/out-of-range FC in valid ROIs')
            frac = float(bad.mean())
            low = float((coverage.coverage < cfg['min_coverage']).mean())
            out[atlas + '_missing_roi_fraction'] = frac
            out[atlas + '_low_coverage_fraction'] = low
            out[atlas + '_min_coverage'] = float(coverage.coverage.min())
            if frac > cfg['review']['missing_roi_fraction_warning'] or low > 0:
                roi_warnings.append(atlas + '_coverage_or_missing_ROI')
        for metric in ('coreg_dice', 'norm_dice'):
            if q[metric] < cfg['review']['registration_dice_warning']:
                out['xcpd_warnings'].append(metric + '_review')
        out['xcpd_warnings'] += roi_warnings
        report = root / (row['sub'] + '.html')
        if not report.is_file() or '<html' not in report.read_text(errors='replace').lower():
            raise ValueError('Participant HTML report missing/invalid')
        out['xcpd_report'] = str(report)
        if cfg['abcc_qc']:
            execs = list(root.glob(row['sub'] + '*executive_summary.html'))
            if not execs:
                raise ValueError('Requested ABCC executive summary missing')
            out['executive_summary'] = str(execs[0])
        if any(root.rglob('crash-*.txt')) or any(root.rglob('crash-*.pklz')):
            raise ValueError('Crash file in derivatives')
        for metric in (['alff','reho'] if cfg['bandpass'] else ['reho']):
            mapfile=file_for(root,row,'*_stat-'+metric+'_boldmap'+('.nii.gz' if cfg['file_format']=='nifti' else '.dscalar.nii'))
            mapimg=nib.load(mapfile)
            if not np.isfinite(np.asanyarray(mapimg.dataobj)).all():raise ValueError('Nonfinite '+metric+' map')
        unexpected = [p for p in root.glob('sub-*/**/func/*_desc-denoised_bold' + ext) if not same_run(p, row)]
        if unexpected:
            raise ValueError('Unselected run appeared in outputs')
        out.update(xcpd_status='success', functional_outputs_valid=True,
                   roi_coverage_status='review' if roi_warnings else 'pass',
                   xcpd_qc_status='fail' if duration < cfg['min_time'] else ('review_required' if out['xcpd_warnings'] else 'pass'))
        if duration < cfg['min_time']:
            out['xcpd_warnings'].append('remaining_duration_below_minimum')
    except (ValueError, KeyError, OSError, TypeError, pd.errors.ParserError) as exc:
        out['xcpd_errors'].append(str(exc))
    return clean(out)


@contextlib.contextmanager
def follow_logs(name, row, observe):
    """Mirror Docker output for an interactive terminal without controlling the container."""
    if not observe:
        yield
        return
    try:
        client = subprocess.Popen(['docker', 'logs', '--follow', '--tail', '1', name],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')
    except OSError:
        yield
        return

    def read_lines():
        for line in client.stdout:
            observe(row, 'container', line)

    reader = Thread(target=read_lines, daemon=True)
    reader.start()
    try:
        yield
    finally:
        # Only terminate the read-only logs client, including on cancellation.
        if client.poll() is None:
            client.terminate()
        try:
            client.wait(timeout=2)
        except subprocess.TimeoutExpired:
            client.kill()
            client.wait()
        reader.join()
        client.stdout.close()


class Pipeline(XcpdReview):
    def __init__(self, path):
        self.config_path = Path(path).resolve()
        settings = load(path)
        cfg = self.cfg = run_configuration(settings, Path(settings.get('repo') or DEFAULT_UPSTREAM).resolve())
        validate_qc_policy(cfg)
        if Path(cfg['repo']) != DEFAULT_UPSTREAM.resolve():
            raise ValueError('Use the integrated protocol source; do not substitute an unreviewed checkout')
        runtime = Path(cfg['root']).expanduser()
        repo_root = LAB_ROOT.parent.resolve()
        if not runtime.is_absolute() or 'ABSOLUTE/PATH' in str(runtime) or runtime.resolve() == Path('/'):
            raise ValueError('Set an actual absolute external runtime root')
        if runtime.resolve() == repo_root or repo_root in runtime.resolve().parents or runtime.resolve() in repo_root.parents:
            raise ValueError('Runtime must be outside the source repository')
        self.protocol_source = inspect_protocol(LAB_ROOT)
        if cfg['combine_runs'] or not cfg['defer_final_decision']:
            raise ValueError('This automatic service requires independent runs and deferred finalization')
        if not cfg['linc_qc']:raise ValueError('LINC QC is required for automated output validation')
        if cfg['nuisance_regressors']=='36P' and not cfg['global_signal_regression']:
            raise ValueError('36P includes GSR; configuration must describe it accurately')
        self.config_id = cfg['run_id'] + '-' + digest(cfg)[:12]
        cfg['_config_id'] = self.config_id
        self.root = Path(cfg['root'])
        self.hub = self.root / 'postprocessing' / self.config_id
        self.hub.mkdir(parents=True, exist_ok=True)
        snapshot = self.hub / 'configuration.json'
        if snapshot.exists() and load(snapshot) != cfg:
            raise ValueError('Configuration collision')
        if not snapshot.exists():
            save(snapshot, cfg)

    def prepare(self, pair):
        self.verify_complete_pair(pair)
        sd = self.stage_dir(pair); pre = sd / 'pre_qc.json'
        if pre.exists():
            result = load(pre)
            if result['config_id'] != self.config_id:
                raise ValueError('Mixed configuration in pre-QC')
            return result['rows']
        sd.mkdir(parents=True, exist_ok=True)
        s8 = sd / 's8'; s8.mkdir(exist_ok=True)
        rows = [inspect_run(g, pair, self.cfg, self.config_id, s8) for g in input_runs(pair, self.cfg)]
        unique(rows, 'pre-QC')
        save(sd / 'configuration.json', self.cfg)
        save(pre, {'config_id': self.config_id, 'created_at': now(), 'rows': rows})
        write_s8_tables(rows, s8)
        save(sd / 'provenance.json', {'created_at': now(), 'pipeline_sha256': sha(__file__),
             'repo_commit': inspect_protocol(LAB_ROOT)['repository_commit'],
             'protocol_source': inspect_protocol(LAB_ROOT),
             's8_sha256': {n: sha(_imaging_metrics.__file__) for n in (
                 'summarize_motion_from_confounds', 'extract_euler_from_freesurfer', 'finalize_inclusion')},
             'shared_sources_sha256': {Path(module.__file__).name: sha(module.__file__)
                                       for module in (_completed_pair, _imaging_metrics, _xcpd_contract, _xcpd_review)},
             'pair_metadata': load(Path(pair) / 'pair_metadata.json'), 'xcpd_image': self.cfg['image']})
        for name, subset in [('auto_qc', rows), ('candidates', [r for r in rows if r['candidate']]),
                             ('excluded', [r for r in rows if r['pre_xcpd_qc_status'] == 'fail']),
                             ('review_required', [r for r in rows if r['pre_xcpd_qc_status'] not in ('pass', 'fail')])]:
            tsv(sd / ('pre_xcpd_' + name + '.tsv'), [{k: v for k, v in r.items() if k != 'input_files'} for r in subset])
        return rows

    def plan_attempt(self, row):
        directory = self.attempt_root(row)
        number = len(list(directory.glob('attempt-*'))) + 1
        return directory / f'attempt-{number:03}', PREFIX + 'xcpd-' + row['sub'].removeprefix('sub-') + '-' + digest([self.config_id, key(row), number])[:12]

    def status_file(self, row):
        if getattr(self, 'scheduled_batch', False):
            return self.attempt_root(row) / 'status.json'
        return self.hub / 'status.json'

    def run_one(self, row, force_retry=False):
        attempt, record = self.latest(row)
        if record and record['status'] == 'skipped_insufficient_time':
            return
        if record and record['status'] == 'success' and (attempt/'output_manifest.json').exists():
            if not (self.hub/'pilot_success.json').exists():
                qc=load(attempt/'output_validation.json')
                if qc['xcpd_status']!='success' or not qc['functional_outputs_valid']:raise ValueError('Success receipt lacks valid outputs')
                save(self.hub/'pilot_success.json',{'at':now(),'config_id':self.config_id,'run':run_key(row),'attempt':str(attempt),'validation':qc})
            return
        if record and record['status'] in ('failed', 'partial'):
            if not force_retry and len(list(self.attempt_root(row).glob('attempt-*'))) >= self.cfg['max_attempts']:
                return
            elapsed = time.time() - dt.datetime.fromisoformat(record['finished_at']).timestamp()
            if not force_retry and elapsed < self.cfg['retry_delay_seconds']:
                return
            record = None
        if not record:
            if shutil.disk_usage(self.root).free < self.cfg['local_reserve_gib'] * 1024**3:
                return
            attempt, name = self.plan_attempt(row)
            attempt.mkdir(parents=True, exist_ok=False)
            for d in ('derivatives', 'work'):
                (attempt / d).mkdir()
            save(attempt / 'bids_filter.json', bids_filter(row, self.cfg))
            input_root = Path(self.cfg.get('fmriprep_root') or Path(row['source_pair']) / 'fmriprep')
            save(attempt / 'expected_input.json', {'relative_bold': str(Path(row['source_bold_file']).relative_to(input_root)),
                 'relative_confounds':str(exact_one([Path(p) for p in row['input_files'] if p.endswith('_desc-confounds_timeseries.tsv')],'Exact selected confounds').relative_to(input_root)),
                 'subject': row['sub'].removeprefix('sub-'), 'session': row['ses'].removeprefix('ses-') or None,
                 'file_format': self.cfg['file_format'], 'atlases': self.cfg['atlases'],
                 'expected_rois': self.cfg['expected_rois'], 'space': self.cfg['space'],
                 'duration_settings':{k:self.cfg[k] for k in ('fd_threshold','min_time','dummy_scans','motion_filter_type','head_radius','censor_between')},
                 'tr':row['tr'],'n_original_volumes':row['n_original_volumes']})
            shutil.copy2(Path(__file__).with_name('_04_03_container_entry.py'), attempt / 'container_entry.py')
            # Seeded command generation publishes a shared immutable source snapshot.
            with (self.hub / 'command.lock').open('a') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                cmd = command(self.cfg, row, attempt, name)
            record = {'status': 'prepared', 'created_at': now(), 'config_id': self.config_id,
                      'container': name, 'command': cmd, 'pipeline_sha256': sha(__file__), 'row': row}
            save(attempt / 'execution.json', record)
        if record['config_id'] != self.config_id:
            raise ValueError('Attempt from another configuration')
        name = record['container']
        observe = getattr(self, 'observe', None)
        if observe:
            observe(row, 'launch')
        result = subprocess.run(['docker', 'inspect', name], capture_output=True, text=True)
        if result.returncode:
            if record['status'] != 'prepared':
                record.update(status='failed', finished_at=now(), error='Previously started container vanished')
                add_timing(record)
                save(attempt / 'execution.json', record)
                refresh_safely(self.root)
                return
            for p, expected in row.get('input_files', {}).items():
                if sha(p) != expected:
                    raise ValueError('Input changed before XCP-D: ' + p)
            record['docker'] = _imaging_resources.docker_versions()
            reference = self.cfg['image']
            image = load_json_command(['docker', 'image', 'inspect', reference])[0]
            if reference not in image.get('RepoDigests', []):
                raise ValueError('XCP-D image digest differs from the configured reference')
            repo = reference.split('@', 1)[0]
            tags = sorted(t for t in image.get('RepoTags') or [] if t.startswith(repo + ':'))
            record['image'] = dict(resolved=reference, image_id=image['Id'], tags=tags,
                                   tag=tags[0] if len(tags) == 1 else None)
            save(attempt / 'execution.json', record)
            cid = subprocess.check_output(record['command'], text=True).strip()
            record['container_id'] = cid
            save(attempt / 'execution.json', record)
            info = load_json_command(['docker', 'inspect', name])[0]
        else:
            info = json.loads(result.stdout)[0]
        if info['Config'].get('Labels', {}).get('adni.config_id') != self.config_id or info['Config']['Labels'].get('adni.run_key') != run_key(row):
            raise ValueError('Container identity collision')
        if 'image' in record and info.get('Image') != record['image']['image_id']:
            raise ValueError('XCP-D container image differs from the recorded image')
        if info['State']['Status'] == 'created':
            subprocess.check_call(['docker', 'start', name], stdout=subprocess.DEVNULL)
        record.update(status='running', started_at=record.get('started_at', now()))
        save(attempt / 'execution.json', record)
        save(self.status_file(row), {'at': now(), 'status': 'xcpd_running', 'run': run_key(row), 'container': name, 'LLM_calls': 0})
        if observe:
            observe(row, 'container')
        with follow_logs(name, row, observe):
            exit_code = self.wait_container(name, row)
        if observe:
            observe(row, 'check')
        record['container_ended_at'] = now()
        try:
            state = load_json_command(['docker', 'inspect', name])[0]['State']
            record['container_started_at'] = state.get('StartedAt')
            record['container_finished_at'] = state.get('FinishedAt')
        except Exception as exc:
            record['timing_observation_error'] = str(exc)
        add_timing(record)
        save(attempt / 'execution.json', record)
        refresh_safely(self.root)
        with (attempt / 'container.log').open('w') as f:
            subprocess.run(['docker', 'logs', name], stdout=f, stderr=subprocess.STDOUT)
        unchanged = all(sha(p) == expected for p, expected in row.get('input_files', {}).items())
        if observe:
            observe(row, 'validate')
        qc = validate_outputs(attempt, row, self.cfg, exit_code)
        if not unchanged:
            qc.update(xcpd_status='partial', functional_outputs_valid=False)
            qc['xcpd_errors'].append('Read-only input hash changed')
        save(attempt / 'output_validation.json', qc)
        if qc['xcpd_status'] == 'success':
            if observe:
                observe(row, 'manifest')
            save(attempt / 'output_manifest.json', {str(p.relative_to(attempt / 'derivatives')): sha(p) for p in sorted((attempt / 'derivatives').rglob('*')) if p.is_file()})
        record.update(status=qc['xcpd_status'], exit_code=exit_code, finished_at=now(), input_unchanged=unchanged)
        add_timing(record)
        save(attempt / 'execution.json', record)
        refresh_safely(self.root)
        self.event('run_finished',run=run_key(row),status=qc['xcpd_status'],exit_code=exit_code,errors=qc['xcpd_errors'])
        save(self.status_file(row),{'at':now(),'status':'run_'+qc['xcpd_status'],'run':run_key(row),'LLM_calls':0})
        if qc['xcpd_status'] == 'success':
            if not (self.hub / 'pilot_success.json').exists():
                save(self.hub / 'pilot_success.json', {'at': now(), 'config_id': self.config_id, 'run': run_key(row), 'attempt': str(attempt), 'validation': qc})

        return qc['xcpd_status']

    def detect_terminal_worker_failure(self, name, row):
        info = load_json_command(['docker', 'inspect', name])[0]
        labels = info['Config'].get('Labels', {})
        if labels.get('adni.config_id') != self.config_id or labels.get('adni.run_key') != run_key(row):
            raise ValueError('Container identity differs during failure monitoring')
        if not info['State'].get('Running'):
            return None
        reason = 'container_oom' if info['State'].get('OOMKilled') else None
        logs = subprocess.run(['docker', 'logs', '--tail', '120', name], capture_output=True, text=True, timeout=25)
        tail = logs.stdout + logs.stderr
        if 'concurrent.futures.process.BrokenProcessPool:' in tail:
            reason = reason or 'broken_process_pool'
        if reason:
            attempt, record = self.latest(row)
            save(attempt / 'runtime_failure.json', {'at': now(), 'reason': reason, 'container': name,
                'container_id': info.get('Id'), 'state': info['State'], 'tail': tail[-16000:],
                'action': 'stop failed container, validate outputs as failure and allow bounded retry'})
            self.event('terminal_worker_failure', container=name, reason=reason)
            subprocess.run(['docker', 'stop', '--time', '10', name], check=True, capture_output=True, text=True, timeout=30)
        return reason

    def wait_container(self,name,row):
        observer=subprocess.Popen(['docker','wait',name],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        while observer.poll() is None:
            time.sleep(self.cfg['poll_seconds'])
            self.detect_terminal_worker_failure(name, row)
            if getattr(self, 'scheduled_batch', False):
                save(self.status_file(row), {'at': now(), 'status': 'xcpd_running', 'run': run_key(row), 'container': name})
                continue
            changed=False
            for pair in self.pairs():
                if (self.stage_dir(pair)/'pre_qc.json').exists():continue
                try:
                    self.prepare(pair);changed=True
                except Exception as exc:self.event('new_pair_pre_qc_error',pair=str(pair),error=str(exc))
            if changed:
                try:self.aggregate()
                except Exception as exc:self.event('aggregation_error',error=str(exc))
            save(self.hub/'status.json',{'at':now(),'status':'xcpd_running','run':run_key(row),'container':name,
                 'S8_new_completions_scanned':True,'LLM_calls':0})
        output,error=observer.communicate()
        if observer.returncode:raise RuntimeError('Docker wait lost connection; will reattach: '+error[-200:])
        return int(output.strip().splitlines()[-1])

    def revalidate(self):
        for pair in self.pairs():
            pre = self.stage_dir(pair) / 'pre_qc.json'
            if not pre.exists() or (self.stage_dir(pair) / 'archive_ready.json').exists():continue
            for row in load(pre)['rows']:
                attempt, record = self.latest(row)
                if not record or record.get('exit_code') != 0 or record['status'] == 'success':continue
                if not all(sha(path)==h for path,h in row['input_files'].items()):raise ValueError('Input changed before revalidation')
                old=attempt/'output_validation.json'
                if old.exists():shutil.copy2(old,attempt/('validation_previous_'+sha(old)[:12]+'.json'))
                qc=validate_outputs(attempt,row,self.cfg,0)
                save(old,qc);record.update(status=qc['xcpd_status'],revalidated_at=now(),validator_sha256=sha(__file__))
                save(attempt/'execution.json',record)
                if qc['xcpd_status']=='success':
                    save(attempt/'output_manifest.json',{str(f.relative_to(attempt/'derivatives')):sha(f) for f in (attempt/'derivatives').rglob('*') if f.is_file()})
                    if not (self.hub/'pilot_success.json').exists():save(self.hub/'pilot_success.json',{'at':now(),'config_id':self.config_id,'run':run_key(row),'attempt':str(attempt),'validation':qc})
            self.mark_ready(pair,load(pre)['rows'])
        self.aggregate()

    def mark_ready(self, pair, rows):
        merged = self.merge(rows)
        complete = all(r.get('xcpd_status') in ('success', 'skipped_insufficient_time') or r['pre_xcpd_qc_status'] == 'fail' for r in merged)
        if not complete:
            return False
        sd = self.stage_dir(pair)
        report_spec = importlib.util.spec_from_file_location('individual_qc_report', Path(__file__).with_name('_04_05_qc_report.py'))
        reports = importlib.util.module_from_spec(report_spec); report_spec.loader.exec_module(reports)
        report_paths = reports.write(Path(pair), clean(merged), self.cfg, self.config_id, output=sd.parents[1])
        receipt = {'status': 'postprocessing_complete_final_QC_pending', 'config_id': self.config_id,
                   'completed_at': now(), 'subject': load(Path(pair) / 'pair_metadata.json')['subject'],
                   'runs': [{k: r.get(k) for k in list(KEYS) + ['pre_xcpd_qc_status', 'xcpd_status', 'xcpd_attempt', 'functional_outputs_valid']} for r in merged]}
        receipt['evidence'] = {str(path.relative_to(sd.parents[1])): sha(path) for path in report_paths}
        for r in merged:
            if r.get('xcpd_status') in ('success', 'skipped_insufficient_time'):
                names = ('execution.json', 'output_validation.json', 'output_manifest.json') if r['xcpd_status']=='success' else ('execution.json','output_validation.json','duration_gate.json')
                for name in names:
                    path = Path(r['xcpd_attempt']) / name
                    receipt['evidence'][str(path.relative_to(sd.parents[1]))] = sha(path)
        receipt['evidence'][str((sd / 'pre_qc.json').relative_to(sd.parents[1]))] = sha(sd / 'pre_qc.json')
        p = sd / 'archive_ready.json'
        if not p.exists():
            save(p, receipt)
        return True

    def once(self, pilot=False, prepare_only=False, retry_failed=False):
        prepared = []
        for pair in self.pairs():
            try:
                prepared.append((pair, self.prepare(pair)))
            except Exception as exc:
                self.event('prepare_error', pair=str(pair), error=str(exc))
        self.aggregate()
        if prepare_only:
            return
        for pair, rows in prepared:
            for row in rows:
                if not row['candidate']:
                    continue
                if retry_failed:
                    _, rec = self.latest(row)
                    if not rec or rec['status'] not in ('failed', 'partial'):continue
                if pilot and (self.hub / 'pilot_success.json').exists():
                    break
                self.run_one(row, force_retry=retry_failed)
                self.aggregate()
                if not (self.hub / 'pilot_success.json').exists():
                    # A failed pilot blocks batch expansion; a later loop retries it.
                    _, current = self.latest(row)
                    if current and current['status']=='skipped_insufficient_time':continue
                    save(self.hub/'status.json',{'at':now(),'status':'pilot_validation_pending_or_blocked','run':run_key(row),
                         'execution_status':current['status'] if current else 'not_started','LLM_calls':0})
                    return
            self.mark_ready(pair, rows)
        save(self.hub / 'status.json', {'at': now(), 'status': 'watching_for_completed_fmriprep', 'config_id': self.config_id, 'LLM_calls': 0})

    def event(self, kind, **fields):
        item = {'at': now(), 'kind': kind, **fields}
        with (self.hub / 'events.jsonl').open('a') as f:
            f.write(json.dumps(item, ensure_ascii=False) + '\n')
        if not getattr(self, 'quiet', False):
            print(json.dumps(item, ensure_ascii=False), flush=True)


def load_json_command(cmd):
    return json.loads(subprocess.check_output(cmd, text=True))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True, help='External private JSON; start from 🔴05-postprocessing-XCP-D/code/config/xcpd_linc.example.json')
    parser.add_argument('action', choices=['preflight', 'pre-qc', 'dry-run', 'pilot', 'once', 'watch', 'retry-failed', 'revalidate', 'collect', 'finalize', 'slurm'])
    parser.add_argument('--cohort-complete', action='store_true')
    parser.add_argument('--mriqc-flags')
    args = parser.parse_args()
    p = Pipeline(args.config)
    if args.action == 'preflight':
        cfg = p.cfg
        for path in (cfg['root'], cfg['repo'], cfg['license'], cfg['templateflow']):
            if not Path(path).exists(): raise ValueError('Required path missing: ' + path)
        cache=p.root/'postprocessing/cache';cache.mkdir(exist_ok=True)
        prefix=['docker','run','--rm','--platform','linux/amd64','--network','none',
                '-e','OPENBLAS_NUM_THREADS=1','-e','MPLCONFIGDIR=/cache/matplotlib','-v',str(cache)+':/cache',cfg['image']]
        versions = subprocess.check_output(prefix + ['--version'], text=True)
        if cfg['xcpd_version'] not in versions: raise ValueError('XCP-D version differs')
        helptext = subprocess.check_output(prefix + ['--help'], text=True)
        (p.hub / 'xcpd-help.txt').write_text(helptext)
        (p.hub / 'xcpd-version.txt').write_text(versions)
        save(p.hub / 'environment.json', {'at': now(), 'os': platform.platform(), 'architecture': platform.machine(), 'cpu_count':os.cpu_count(),
             'slurm': shutil.which('sbatch'), 'apptainer': shutil.which('apptainer'), 'docker_image': cfg['image'], 'version': versions.strip(),
             'local_free_bytes': shutil.disk_usage(p.root).free,'repo_commit':inspect_protocol(LAB_ROOT)['repository_commit']})
        print(versions.strip(), p.hub); return
    if args.action == 'finalize':
        if not args.cohort_complete: raise ValueError('Explicit --cohort-complete required; automatic loop never finalizes')
        p.aggregate(cohort_ready=True, mriqc_flags=args.mriqc_flags); return
    if args.action == 'collect':
        p.aggregate()
        # Plot only on demand, avoiding repeated plotting work in the watch loop.
        try:
            import matplotlib
            matplotlib.use('Agg')
            import matplotlib.pyplot as plt
            frame = pd.read_csv(p.hub / 'final_qc_master.tsv', sep='\t')
            fig, axes = plt.subplots(1, 3, figsize=(12, 3))
            for ax, metric in zip(axes, ('mean_fd', 'censoring_proportion', 'remaining_duration_sec')):
                data = pd.to_numeric(frame.get(metric, pd.Series(dtype=float)), errors='coerce').dropna()
                ax.hist(data, bins=min(20, max(1, len(data))))
                ax.set_title(metric + f' (n={len(data)})')
            fig.tight_layout(); fig.savefig(p.hub / 'qc_distributions.png', dpi=160); plt.close(fig)
        except ImportError:
            p.event('plot_skipped', reason='matplotlib unavailable; numerical summaries retained')
        return
    with (p.hub / 'worker.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX if args.action == 'watch' else fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == 'revalidate':p.revalidate();return
        if args.action in ('pre-qc', 'dry-run', 'slurm'):
            p.once(prepare_only=True)
            commands = []
            for pair in p.pairs():
                fp = p.stage_dir(pair) / 'pre_qc.json'
                if not fp.exists(): continue
                for row in load(fp)['rows']:
                    if row['candidate']:
                        attempt, name = p.plan_attempt(row)
                        commands.append({'run': run_key(row), 'bids_filter': bids_filter(row, p.cfg), 'command': command(p.cfg, row, attempt, name)})
            save(p.hub / 'dry_run.json', commands)
            if args.action == 'slurm':
                # Export only; never submit jobs automatically.
                s = p.cfg['slurm']
                script = ['#!/bin/bash', f'#SBATCH --partition={s["partition"]}', f'#SBATCH --cpus-per-task={s["cpus"]}', f'#SBATCH --mem={s["mem_gb"]}G', f'#SBATCH --time={s["time"]}', f'#SBATCH --array=0-{max(0, len(commands)-1)}', 'set -euo pipefail', '# Review paths and the Apptainer image on the target cluster before submission.', 'python3 ' + shlex.quote(str((Path(__file__).resolve().parents[2] / 'slurm/04_04_slurm_task.py').resolve(strict=True))) + ' ' + shlex.quote(str(p.config_path)) + ' "$SLURM_ARRAY_TASK_ID"']
                (p.hub / 'xcpd_array.slurm').write_text('\n'.join(script) + '\n')
            print(json.dumps({'candidates': len(commands), 'mapping': str(p.hub / 'dry_run.json')})); return
        while True:
            try:
                p.once(pilot=args.action == 'pilot', retry_failed=args.action == 'retry-failed')
            except Exception as exc:
                p.event('worker_error', error=f'{type(exc).__name__}: {exc}')
                if args.action != 'watch': raise
            if args.action != 'watch': break
            time.sleep(p.cfg['poll_seconds'])


if __name__ == '__main__':
    main()
