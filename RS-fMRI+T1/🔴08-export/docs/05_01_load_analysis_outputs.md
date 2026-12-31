# Export and load analysis data

## Analysis data from a completed study

<a id="run-options"></a>

### Run options

In the [Run block](../README.md#run), set absolute paths for `REPO` and Step 7’s `ADNI_WORK_DIR`. Remove `#` from the options you need.

| Option | Use |
|---|---|
| `--review-dir` | Set `PREVIOUS_STEP` to the recorded Step 7 folder. Default · automatic lookup. |
| `--step-dir` | Set `STEP_NAME` for an output folder directly inside the study. Default · `Step08_export`. |
| `--format tsv` | Default · tab-separated tables and FC matrices. |
| `--format parquet` | Parquet tables and `fc.tsv`. Requires [PyArrow](../../🔴00-installation/docs/step8_pyarrow.md). |
| `--format rds` | Per-atlas `analysis.rds` with tables and FC, plus `scans.tsv` and `fc.tsv`. Requires [Rscript](../../🔴00-installation/docs/step7_r.md). |
| `--format bids` | Copy [eligible Step 3 images and sidecars](#eligible-bids-images). |
| `--help` | Print usage and exit. |

For Parquet, uncomment `set -- "$@" --format parquet` and leave the other formats commented. Rerun the same command to verify the export. Changed inputs or outputs stop verification.

## Eligible BIDS images

Allow space for independent copies in `Step08_export/analysis/<config-id>/bids/`. Step 8 uses Step 3 mappings and preserves the original BOLD and T1w NIfTI and JSON bytes.

Check each participant mapping and session’s `*_scans.tsv`. Only eligible sessions appear. Selection history, QC, Step 4A repairs and derivatives stay in the study. Keep ZIPs for restoration.

<a id="choose-a-table-format"></a>

## Analysis bundles

Find each bundle in `Step08_export/analysis/<config-id>/<format>/<PTID>/<pair>/`. Step 8 checks MRIQC and fMRIPrep identities, XCP-D records and file hashes.

## Find a successful run

Follow `run_dir` from a row with `xcpd_status=success` to the atlas folder. Step 8 checks volume counts, censor masks, ROI order and Pearson correlations against the retained series.

| File | Contents |
|---|---|
| `scans.tsv` or `scans.parquet` | One row per run with IDs, commit, profile and QC status. |
| `volume_qc` | Acquisition index, time, dummy and retention flags, motion, DVARS and retained row. |
| `fmriprep_confounds`, `denoising_design` | Original confounds and post-dummy XCP-D design keyed by volume. |
| `run_qc`, `mriqc`, `freesurfer` | LINC QC, MRIQC metrics and structural measures with units and sources. |
| `atlas-<atlas>/roi_timeseries` | Retained volumes, times and BOLD values in matrix column order. |
| `atlas-<atlas>/roi_features` | ROI labels, ALFF, ReHo and coverage in matrix order. |
| `atlas-<atlas>/fc.tsv` | Labelled XCP-D Pearson matrix. 4S256Parcels has 256 × 256 entries. |
| `manifest.json` | Export format and SHA-256 checksums of source and exported files. |

Volume and retained row numbers start at 1. Time starts at 0. Censor flags cover post-dummy volumes. Missing values stay missing. See [Step 7 decisions](../../🔴07-quality-control/docs/06_00_review_cohort.md) for eligibility.

## Load an atlas matrix

From the atlas folder, read `analysis.rds` in R or `fc.tsv` in Python. RDS stores data frames and a named numeric matrix `fc`.

```r
result <- readRDS("analysis.rds")
dim(result$fc)
head(result$volume_qc)
```

```python
import pandas as pd

fc = pd.read_csv("fc.tsv", sep="\t", index_col=0, na_values=["n/a"], float_precision="round_trip")
```

For Parquet time series, open the corresponding Parquet atlas folder.

```python
import pandas as pd

roi_time_series = pd.read_parquet("roi_timeseries.parquet")
```

## Scalar summaries from historical archives

For older archives, set [manual paths](../../🔴00-installation/docs/00_02_manual_setup.md#paths-for-a-manual-run) in `RS-fMRI+T1/`. Point `--archive-root` to the parent of participant folders with verified receipts. Use a separate status file.

```sh
python support/workflow/00_03_inspect_pipeline.py export-results \
  --archive-root "$DATA/archive" --status "$RESULTS/metrics-status.json"
```

Add `--watch` for 120-second updates. The [summary script](../code/_05_03_summarize_scans.py) writes `metrics.csv`, `metrics.tsv`, `metrics_dictionary.csv`, `export_manifest.json` and `index.html` under each eligible pair’s `results/`.

Open `index.html` for FreeSurfer volumes and thickness, QC, ReHo, ALFF, coverage and reports. Missing values remain NA. Time series and matrices stay in their original files.

## Sources

[Fischl et al. (2002)](https://pubmed.ncbi.nlm.nih.gov/11832223/) · [Fischl and Dale (2000)](https://doi.org/10.1073/pnas.200033797) · [Zang et al. (2004)](https://doi.org/10.1016/j.neuroimage.2003.12.030) · [Zang et al. (2007)](https://doi.org/10.1016/j.braindev.2006.07.002) · [Mehta et al. (2024)](https://doi.org/10.1162/imag_a_00257) · [export evidence record](../../support/docs/00_09_stage_evidence.md#stage-12)
