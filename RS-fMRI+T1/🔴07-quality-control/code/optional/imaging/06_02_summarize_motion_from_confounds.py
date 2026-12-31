#!/usr/bin/env python

import argparse
import os
import glob
import pandas as pd
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from support.pipeline._imaging_metrics import (
    compute_fd_power_from_params, parse_bids_from_confounds, process_confounds,
)

def main():
    parser = argparse.ArgumentParser(
        description="Summarize motion from fMRIPrep confounds files."
    )
    parser.add_argument(
        "--derivatives-dir",
        required=True,
        help="Path to fMRIPrep derivatives directory (the one that contains sub-*/ses-*/func/).",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        help="Directory to write motion_summary.tsv and motion_timeseries.tsv",
    )
    parser.add_argument(
        "--fd-thresh",
        type=float,
        default=0.5,
        help="FD_P threshold (mm) for flagging high-motion frames (default: 0.5).",
    )
    args = parser.parse_args()

    confounds_glob = os.path.join(
        args.derivatives_dir,
        "sub-*",
        "ses-*",
        "func",
        "*_desc-confounds_timeseries.tsv",
    )
    confound_files = sorted(glob.glob(confounds_glob))

    if not confound_files:
        raise RuntimeError(f"No confounds files found with pattern: {confounds_glob}")

    os.makedirs(args.output_dir, exist_ok=True)

    summary_rows = []
    ts_rows = []

    for cf in confound_files:
        try:
            summary, ts_df = process_confounds(cf, fd_thresh=args.fd_thresh)
        except Exception as e:
            print(f"[WARN] Skipping {cf} due to error: {e}")
            continue

        summary_rows.append(summary)
        ts_rows.append(ts_df)

    motion_summary = pd.DataFrame(summary_rows)
    motion_timeseries = pd.concat(ts_rows, ignore_index=True)

    summary_path = os.path.join(args.output_dir, "motion_summary.tsv")
    timeseries_path = os.path.join(args.output_dir, "motion_timeseries.tsv")

    motion_summary.to_csv(summary_path, sep="\t", index=False)
    motion_timeseries.to_csv(timeseries_path, sep="\t", index=False)

    print(f"Wrote motion summary to {summary_path}")
    print(f"Wrote motion timeseries to {timeseries_path}")


if __name__ == "__main__":
    main()
