#!/usr/bin/env python

import argparse
import os
import pandas as pd
import numpy as np
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.pipeline._imaging_metrics import assess_sessionwise_euler


def mriqc_exclude_column(iqm: pd.DataFrame) -> pd.Series:
    """Return nullable 0/1 flags; unknown or incomplete QC is never a pass.

    Accepts the column ``exclude_mriqc`` directly, or derives it from the
    ``adni_outlier_pipeline.R`` outputs ``excluded_any`` (bool) / ``qc_status_any``
    ("excluded"/"included"), so the R QC table can be used without renaming.
    """
    if "exclude_mriqc" in iqm.columns:
        col = iqm["exclude_mriqc"]
    elif "excluded_any" in iqm.columns:
        col = iqm["excluded_any"]
    elif "qc_status_any" in iqm.columns:
        col = iqm["qc_status_any"]
    else:
        raise ValueError(
            "MRIQC outliers file must have one of: 'exclude_mriqc', 'excluded_any', "
            "'qc_status_any'.")

    def to01(v):
        token = str(v).strip().lower()
        if token in ("1", "1.0", "true", "yes", "excluded", "fail"):
            return 1
        if token in ("0", "0.0", "false", "no", "included", "pass"):
            return 0
        return pd.NA

    flags = col.map(to01).astype('Int64')
    if 'qc_metrics_complete' in iqm:
        complete = iqm.qc_metrics_complete.astype(str).str.strip().str.lower().isin(('1', '1.0', 'true', 'yes'))
        flags.loc[~complete & flags.ne(1).fillna(True)] = pd.NA
    return flags


def compute_sitewise_euler_exclusion(euler_df):
    """
    Historical subject-averaged helper retained for frozen-source compatibility.
    New S8/S10 entry points use assess_sessionwise_euler instead.

    Expects columns:
      - 'sub'  : subject ID (e.g., 'sub-ADNI941S7074')
      - 'site' : site code (e.g., '941')
      - 'avg_en' : average Euler number (negative values)

    Returns:
      - euler_flags: pd.Series indexed by sub, True if subject should be excluded.
      - removed_subjects: list of subs to exclude.
    """
    tmp = (
        euler_df
        .groupby("sub", as_index=True)
        .agg({"avg_en": "mean", "site": "first"})
        .copy()
    )

    euler_nums = tmp["avg_en"].to_numpy(dtype=np.float32)
    site_series = tmp["site"].astype(str).copy()
    subjects = tmp.index.to_numpy()

    # Map site strings to integer codes (factorize is dtype-safe across pandas
    # versions; assigning ints into a string-dtype Series fails on newer pandas).
    codes, _ = pd.factorize(site_series)
    sites = codes.astype(np.int32)

    transformed = np.full_like(euler_nums, np.nan, dtype=np.float32)
    for site in np.unique(sites):
        mask = sites == site
        vals = euler_nums[mask]

        # only use negative Euler values
        neg_mask = vals < 0
        safe_vals = np.full_like(vals, np.nan, dtype=np.float32)
        safe_vals[neg_mask] = np.sqrt(-vals[neg_mask])

        med = np.nanmedian(safe_vals)
        transformed[mask] = safe_vals - med

    good_mask = np.logical_or(transformed <= 5, np.isnan(transformed))
    bad_mask = np.logical_not(good_mask)

    removed_subjects = list(subjects[bad_mask])

    euler_flags = pd.Series(False, index=subjects, name="exclude_euler")
    euler_flags.loc[removed_subjects] = True

    print(f"{len(removed_subjects)} subjects removed based on sitewise Euler.")
    return euler_flags, removed_subjects


def main():
    parser = argparse.ArgumentParser(
        description="Combine motion + sitewise Euler + MRIQC to derive final inclusion/exclusion."
    )
    parser.add_argument(
        "--motion-summary",
        required=True,
        help="Path to motion_summary.tsv from summarize_motion_from_confounds.py",
    )
    parser.add_argument(
        "--euler-summary",
        required=True,
        help="Path to euler_summary.tsv from extract_euler_from_freesurfer_logs.py",
    )
    parser.add_argument(
        "--iqm-outliers",
        default=None,
        help="Optional MRIQC outlier TSV with at least columns [sub, ses, exclude_mriqc].",
    )
    parser.add_argument(
        "--valid-sessions",
        default=None,
        help=(
            "Optional table with [sub, ses] listing the sessions that legitimately "
            "reached final QC (e.g. the sequential fMRIPrep survivors from "
            "collect_sample_sizes.py --dump-stage fmriprep). Motion-summary rows not "
            "in this list are dropped from BOTH output tables, since they were "
            "excluded at an earlier pipeline stage rather than at final QC."
        ),
    )
    parser.add_argument(
        "--fd-mean-thresh",
        type=float,
        default=0.5,
        help="Exclude runs with mean FD_P above this threshold (default: 0.5 mm).",
    )
    parser.add_argument(
        "--fd-prop-thresh",
        type=float,
        default=0.30,
        help="Exclude runs with > this proportion of frames above FD_P threshold (default: 0.30).",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        help="Directory to save included_sessions.tsv and excluded_sessions.tsv",
    )
    parser.add_argument('--euler-min-reference-subjects', type=int, default=10,
                        help='Project safeguard for site references, not a literature cutoff (default: 10).')
    parser.add_argument('--euler-threshold', type=float, default=5.0)
    args = parser.parse_args()

    motion = pd.read_csv(args.motion_summary, sep="\t")
    euler = pd.read_csv(args.euler_summary, sep="\t")

    # Restrict to the sequentially-valid universe (sessions that survived every
    # earlier stage) so final QC only ever includes/excludes sessions that
    # legitimately reached it. Leaked sessions are dropped, not marked excluded.
    if args.valid_sessions is not None:
        sep = "\t" if os.path.splitext(args.valid_sessions)[1].lower() in (".tsv", ".tab") else ","
        valid = pd.read_csv(args.valid_sessions, sep=sep)
        for col in ("sub", "ses"):
            if col not in valid.columns:
                raise ValueError(f"--valid-sessions file must have a '{col}' column.")
        valid_ids = valid[["sub", "ses"]].astype(str).drop_duplicates()
        before = len(motion)
        motion = motion.astype({"sub": str, "ses": str}).merge(
            valid_ids, on=["sub", "ses"], how="inner")
        print(f"Restricted to {len(motion)} of {before} motion rows via --valid-sessions "
              f"(dropped {before - len(motion)} sessions excluded at an earlier stage).")

    for col in ('sub', 'ses'):
        motion[col] = motion[col].fillna('').astype(str)
    assessment = assess_sessionwise_euler(euler, args.euler_min_reference_subjects, args.euler_threshold)
    merged = motion.merge(assessment, on=['sub', 'ses'], how='left', validate='many_to_one')

    # Optional MRIQC exclusions
    if args.iqm_outliers is not None:
        sep = '\t' if os.path.splitext(args.iqm_outliers)[1].lower() in ('.tsv', '.tab') else ','
        iqm = pd.read_csv(args.iqm_outliers, sep=sep)
        for col in ('sub', 'ses'):
            iqm[col] = iqm[col].fillna('').astype(str)
        if iqm.duplicated(['sub', 'ses']).any():
            raise ValueError('Duplicate MRIQC session identities')
        iqm["exclude_mriqc"] = mriqc_exclude_column(iqm)
        merged = merged.merge(
            iqm[["sub", "ses", "exclude_mriqc"]],
            on=["sub", "ses"],
            how="left", validate='many_to_one',
        )
    else:
        merged["exclude_mriqc"] = pd.NA

    # Apply motion + Euler + MRIQC exclusion rules
    reasons = []
    exclude_flags = []
    statuses = []

    for _, row in merged.iterrows():
        row_reasons = []
        missing = []

        mean_fd = pd.to_numeric(row['mean_fd_p'], errors='coerce')
        proportion = pd.to_numeric(row['prop_fd_p_over_thresh'], errors='coerce')
        if not np.isfinite(mean_fd) or mean_fd < 0 or not np.isfinite(proportion) or not 0 <= proportion <= 1:
            missing.append('motion_metrics_missing_or_invalid')
        if mean_fd > args.fd_mean_thresh:
            row_reasons.append(f"mean_fd_p>{args.fd_mean_thresh}")

        if proportion > args.fd_prop_thresh:
            row_reasons.append(f"prop_fd_p_over_thresh>{args.fd_prop_thresh}")

        if pd.isna(row['exclude_euler']):
            missing.append('euler_missing_or_review_required')
        elif row["exclude_euler"] == 1:
            row_reasons.append("euler_site_outlier")

        if pd.isna(row['exclude_mriqc']):
            missing.append('mriqc_missing_or_invalid')
        elif row["exclude_mriqc"] == 1:
            row_reasons.append("mriqc_outlier")

        if row_reasons:
            exclude_flags.append(1)
            reasons.append(";".join(row_reasons))
            statuses.append('exclude')
        elif missing:
            exclude_flags.append(pd.NA)
            reasons.append(';'.join(missing))
            statuses.append('pending_review')
        else:
            exclude_flags.append(0)
            reasons.append("")
            statuses.append('include')

    merged["exclude"] = exclude_flags
    merged["exclude_reason"] = reasons
    merged['qc_status'] = statuses

    os.makedirs(args.output_dir, exist_ok=True)

    included = merged[merged.qc_status == 'include'].copy()
    excluded = merged[merged.qc_status == 'exclude'].copy()
    pending = merged[merged.qc_status == 'pending_review'].copy()

    included_path = os.path.join(args.output_dir, "included_sessions.tsv")
    excluded_path = os.path.join(args.output_dir, "excluded_sessions.tsv")

    included.to_csv(included_path, sep="\t", index=False)
    excluded.to_csv(excluded_path, sep="\t", index=False)
    pending.to_csv(os.path.join(args.output_dir, 'pending_review.tsv'), sep='\t', index=False)

    print(f"Wrote {len(included)} included rows to {included_path}")
    print(f"Wrote {len(excluded)} excluded rows to {excluded_path}")
    print(f'Wrote {len(pending)} pending rows; incomplete QC is not inclusion')


if __name__ == "__main__":
    main()
