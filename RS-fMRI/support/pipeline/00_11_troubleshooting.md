# Troubleshooting

Common problems, organized by pipeline step, and where the repo already has
tooling or notes to help. See each step's `README.md` for full detail.

## General

- **A script can't find its inputs / writes to the wrong place.** Almost every
  path is read from `config/config_adni.yaml` via `utils.config_tools`. Check the
  resolved value with, e.g., `python -m utils.config_tools paths.clinica_bids_dir`.
  Most scripts also accept `--config /path/to/other.yaml`, and many take explicit
  `--*` path overrides.
- **`ModuleNotFoundError` / wrong Python.** Activate the `env_adni` environment
  (`env/env_adni.yml`) for the utilities, QC/analysis scripts, and tests. For stage 2, activate the study environment and check that `command -v dcm2niix` prints a path.

## Step 2–3 — Download & organize

- **Downloaded files don't match the collection.** Use
  `support/provenance/notebook_sources/s3_organize/dicom_download_qc.ipynb` to reconcile the unzipped DICOM tree
  against the LONI image-collection CSV and isolate the T1w / T2w / rs-fMRI
  series.
- **Subject directory names look wrong.** `02-bids/code/02_01_create_dicom_dir_csv.sh` only
  inventories directories matching the ADNI `NNN_S_NNNN` convention and warns
  about (skips) the rest.

## Step 4 — DICOM to BIDS with dcm2niix

- **An Image ID is missing.** Check the stage 01 download list and the contents of the selected Image ID directory. Pass the common extracted download root or the participant directory with `original --dicom`. Inspect the audit for missing participant or date evidence and duplicate Image ID directories.
- **A series is held.** Open `02-bids/rawdata/sourcedata/conversion/conversion-audit.tsv`. Once dcm2niix has run, its output is in the adjacent `series/I<number>.log`. Use a fresh destination after correcting an input. [Conversion guide](../../02-bids/docs/02_04_convert_dicom.md)

## Step 4b — Philips SliceTiming

- **fMRIPrep skipped slice-time correction on Philips scans.** Their BOLD
  sidecars have no `SliceTiming` because dcm2niix cannot recover it from Philips
  DICOMs. Run `02-bids/code/02_04_insert_philips_slicetiming.py`; the report TSV
  lists per-scan status (`written`, `unmatched`, `validation_failed`, …).

## Step 5 — Post-Clinica QC

- **Sessions missing T1w or NIfTI/JSON.** The heuristics write
  `missing_t1w.tsv` / `missing_data.tsv` (config `qc.heuristics_missing_*`)
  identifying exactly which sessions were dropped and why.

## Step 6 — MRIQC

- **Outlier detection errors about missing R packages.** `03-preprocessing/code/diagnostics/03_09_mriqc_outliers.R`
  needs `tidyverse`, `rrobot`, `ggrain`, `shadowtext`, `patchwork`.
- **`shellcheck` noise in CI.** The lint job runs at `--severity=warning`; the
  existing scripts have benign info/style notes that are not failures.

## Step 7 — fMRIPrep

- **Many subjects failed in a large run.** `03-preprocessing/code/diagnostics/03_12_fmriprep_error_report.py`
  classifies failures (CLI misuse, FreeSurfer license, OOM/timeout, missing BOLD,
  template/BIDS issues) from Slurm logs + crashfiles into a CSV, and
  `03-preprocessing/code/slurm/03_13_rerun_fmriprep_bold_create_job_array.sh` builds a clean rerun list of subjects
  that have BOLD on disk but no preprocessed output.
- **Re-running only some subjects/sessions.** Use `--subject-list` / `--subjects`
  (whole subjects) or `--sessions-csv` (specific sessions) on
  `03-preprocessing/code/slurm/03_11_run_fmriprep_bids_filter_array_all.sh`, with `--ignore-done` to redo completed
  subjects.

## Step 8 — Final QC

- **Sample-size cascade goes up between stages / final counts don't match.** If
  the pipeline was not run strictly in order, sessions can leak into a later
  stage. `06-quality-control/code/06_08_collect_sample_sizes.py` chain-intersects the stages so the cascade is
  monotonic, and `06-quality-control/code/06_04_finalize_inclusion.py --valid-sessions` keeps the final tables
  sequentially consistent.

Found a problem not covered here? Please open a GitHub issue.
