"""Shared fMRIPrep motion and FreeSurfer Euler measurements for XCP-D and cohort QC."""
import os
import re

import numpy as np
import pandas as pd


def parse_bids_from_confounds(path):
    """
    Extract sub, ses, task, run from a confounds TSV filename.
    Assumes filenames like:
      sub-XXX_ses-YYY_task-rest_run-01_desc-confounds_timeseries.tsv
    """
    fname = os.path.basename(path)
    tokens = fname.split("_")
    info = {"sub": None, "ses": None, "task": None, "run": None}
    for t in tokens:
        if t.startswith("sub-"):
            info["sub"] = t
        elif t.startswith("ses-"):
            info["ses"] = t
        elif t.startswith("task-"):
            info["task"] = t
        elif t.startswith("run-"):
            info["run"] = t
    return info

def compute_fd_power_from_params(df, trans_cols, rot_cols, radius=50.0):
    """
    Compute Power FD (FD_P) from motion parameters:
    FD_i = sum(|Δtrans|) + R * sum(|Δrot|),
    where rotations are in radians and R is in mm.
    """
    # Ensure all needed columns exist
    for c in trans_cols + rot_cols:
        if c not in df.columns:
            raise ValueError(f"Missing motion column '{c}' in confounds file.")

    trans = df[trans_cols].values
    rots = df[rot_cols].values  # radians

    # differences across time (prepend zeros for first frame)
    d_trans = np.vstack([np.zeros((1, 3)), np.diff(trans, axis=0)])
    d_rots = np.vstack([np.zeros((1, 3)), np.diff(rots, axis=0)])

    fd = np.abs(d_trans).sum(axis=1) + radius * np.abs(d_rots).sum(axis=1)
    return fd

def process_confounds(confounds_path, fd_thresh):
    info = parse_bids_from_confounds(confounds_path)

    df = pd.read_csv(confounds_path, sep="\t")

    # FD_P: prefer the fMRIPrep column, otherwise compute it
    if "framewise_displacement" in df.columns:
        fd_p = pd.to_numeric(df['framewise_displacement'], errors='raise').to_numpy(dtype=float).copy()
        if len(fd_p) and np.isnan(fd_p[0]):
            fd_p[0] = 0.0
    else:
        fd_p = compute_fd_power_from_params(
            df,
            trans_cols=["trans_x", "trans_y", "trans_z"],
            rot_cols=["rot_x", "rot_y", "rot_z"],
        )
    if not len(fd_p) or not np.isfinite(fd_p).all() or (fd_p < 0).any():
        raise ValueError('FD must be finite/nonnegative; only the first undefined frame may become zero')

    # DVARS: prefer std_dvars, fall back to dvars, else NaN
    if "std_dvars" in df.columns:
        dvars = df["std_dvars"].values
    elif "dvars" in df.columns:
        dvars = df["dvars"].values
    else:
        dvars = np.full_like(fd_p, np.nan, dtype=float)

    n_tp = len(fd_p)
    over_thresh = fd_p > fd_thresh
    prop_over = over_thresh.mean()

    # Basic summary metrics
    motion_summary = {
        "sub": info["sub"],
        "ses": info["ses"],
        "task": info["task"],
        "run": info["run"],
        "n_volumes": n_tp,
        "mean_fd_p": float(np.nanmean(fd_p)),
        "median_fd_p": float(np.nanmedian(fd_p)),
        "max_fd_p": float(np.nanmax(fd_p)),
        "prop_fd_p_over_thresh": float(prop_over),
        "n_fd_p_over_thresh": int(over_thresh.sum()),
        "mean_dvars": float(np.nanmean(dvars)),
    }

    # Per-timepoint table
    idx = np.arange(n_tp)
    ts_df = pd.DataFrame({
        "sub": info["sub"],
        "ses": info["ses"],
        "task": info["task"],
        "run": info["run"],
        "t": idx,
        "FD_P": fd_p,
        "DVARS": dvars,
        "FD_P_over_thresh": over_thresh.astype(int),
    })

    return motion_summary, ts_df


def parse_euler_from_log(log_file):
    """
    Parse Euler numbers from a recon-all.log file using the pattern:

      ... orig.nofix lheno <lh_value>, rheno <rh_value> ...

    Returns (lh_en, rh_en) as floats, or (None, None) if not found.
    """
    eno_line = None
    with open(log_file, "r") as f:
        for line in f:
            if re.search(r"orig\.nofix lheno", line):
                eno_line = line

    if eno_line is None:
        return None, None

    parts = eno_line.split()
    try:
        lh = float(parts[3].rstrip(","))  # remove trailing comma
        rh = float(parts[6])
    except (IndexError, ValueError):
        return None, None

    return lh, rh


def assess_sessionwise_euler(euler_df, min_reference_subjects=10, threshold=5.0):
    """Score each reconstruction; a small/invalid reference requires review.

    The site reference is the median of participant medians in sqrt(-Euler)
    space, preventing repeated visits from overweighting the reference. Each
    session is compared separately: its quality is never averaged with visits.
    The minimum reference count is a project safeguard, not a validated
    universal biological threshold. Euler values from 0 through 2 are valid
    topologies and map to zero; nonfinite values or values above 2 are invalid.
    """
    if type(min_reference_subjects) is not int or min_reference_subjects < 3:
        raise ValueError('At least three reference participants must be required')
    if not np.isfinite(threshold) or threshold <= 0:
        raise ValueError('Euler threshold must be finite and positive')
    required = ['sub', 'ses', 'site', 'avg_en']
    if any(c not in euler_df for c in required):
        raise ValueError('Euler table requires sub, ses, site and avg_en')
    optional = [c for c in ('reconstruction_id', 'mt1_image_id') if c in euler_df]
    frame = euler_df[required + optional].copy()
    for col in ('sub', 'ses', 'site'):
        frame[col] = frame[col].fillna('').astype(str).str.strip()
    if frame['sub'].eq('').any():
        raise ValueError('Euler reconstruction requires a participant identity')
    frame['avg_en'] = pd.to_numeric(frame.avg_en, errors='coerce')
    frame = frame.drop_duplicates()
    if frame.duplicated(['sub', 'ses']).any():
        raise ValueError('Conflicting Euler evidence for the same reconstruction/session')
    frame['exclude_euler'] = pd.Series(pd.NA, index=frame.index, dtype='Int64')
    frame['euler_qc_status'] = 'invalid_metric'
    frame['euler_qc_reason'] = 'missing_or_invalid_euler_or_site'
    frame['euler_reference_subjects'] = 0
    frame['euler_site_reference'] = np.nan
    known_site = ~frame.site.str.lower().isin(('', 'na', 'nan', 'unknown', 'none'))
    valid = np.isfinite(frame.avg_en) & frame.avg_en.le(2) & known_site
    frame['_transformed'] = np.sqrt((-frame.avg_en).clip(lower=0))
    for site, group in frame.loc[valid].groupby('site'):
        participants = group.groupby('sub')['_transformed'].median()
        reference = float(participants.median())
        frame.loc[group.index, 'euler_reference_subjects'] = len(participants)
        frame.loc[group.index, 'euler_site_reference'] = reference
        if len(participants) < min_reference_subjects:
            frame.loc[group.index, 'euler_qc_status'] = 'insufficient_reference'
            frame.loc[group.index, 'euler_qc_reason'] = 'site_reference_below_project_minimum'
            continue
        excluded = group['_transformed'] - reference > threshold
        frame.loc[group.index, 'exclude_euler'] = excluded.astype(int)
        frame.loc[group.index, 'euler_qc_status'] = np.where(excluded, 'fail', 'pass')
        frame.loc[group.index, 'euler_qc_reason'] = np.where(excluded, 'euler_site_outlier', '')
    return frame.drop(columns='_transformed').reset_index(drop=True)
