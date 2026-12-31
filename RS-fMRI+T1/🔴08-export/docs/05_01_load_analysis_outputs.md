# Load analysis data and scalar summaries

## Analysis data from a completed study

<a id="run-options"></a>

### Run options

In the [Run block](../README.md#run), set `REPO` to the absolute repository path and `ADNI_WORK_DIR` to the same analysis workspace used in Step 7. Step 8 follows the recorded Step 6 merge to the cohort created from the participant ZIPs. For a standalone merged cohort or direct review after Step 5, keep the same directory used in Step 7. Remove the leading `#` from each option you need.

- `--review-dir` specifies the Step 7 review folder. Step 8 looks it up automatically by default. To pass it explicitly, set `PREVIOUS_STEP` to the folder name used for `STEP_NAME` in Step 7 and uncomment the option. Step 8 checks the path against the study record before creating the output folder.
- `--step-dir` selects the export folder directly inside the study. New exports use `Step08_export` by default. To use a different folder, edit `STEP_NAME` and uncomment the option. Use the same folder for retries.
- `--format` selects a [table format](#choose-a-table-format) or [eligible BIDS images](#eligible-bids-images). Leave all format lines commented for TSV or uncomment one line per run.
- `--help` prints the command syntax and exits.

[Export the final imaging-included and clinically eligible postprocessing results](../README.md). The exporter verifies the published MRIQC and fMRIPrep identities, the XCP-D completion and execution records, and the recorded checksums of the XCP-D files it reads. It also checks the volume counts, censor mask, ROI order, and the Pearson matrix against the retained time series.

## Eligible BIDS images

Uncomment `--format bids` in the [Run block](../README.md#run) to create `Step08_export/analysis/<config-id>/bids/`. This optional export makes independent copies of the Step 3 BOLD and matching T1w NIfTI and JSON files, records only the included sessions in each participant JSON and writes a scan list per session. It needs the participant records created in Step 3 and enough space for the copies.

The image files and sidecars retain their original Step 3 bytes. The export creates a smaller mapping with participant IDs and eligible sessions only. It omits the study selection and QC history. Step 4A corrections and processed derivatives stay in the study. Keep the participant ZIPs for restoration.

## Choose a table format

| Option | Exported files |
|---|---|
| `--format tsv` | Tab-separated analysis tables and FC matrices. This is the default. |
| `--format parquet` | Analysis tables in Parquet and FC matrices in TSV. Install [PyArrow](../../🔴00-installation/docs/step8_pyarrow.md) first. |
| `--format rds` | Tables and the FC matrix in each atlas’s `analysis.rds`, plus `scans.tsv` and `fc.tsv`. Step 8 uses [Rscript from Step 7](../../🔴00-installation/docs/step7_r.md) to write and verify the RDS file. |

Each bundle lives under `Step08_export/analysis/<config-id>/<format>/<participant>/<pair>/`. Rerunning the command verifies the existing bundle. Changed sources or files stop the export and leave the bundle intact.

## Find a successful run

Use the `run_dir` for a row with `xcpd_status=success`. Its atlas folder contains the matrix.

| File | Contents |
|---|---|
| `scans.tsv` or `scans.parquet` | One row per run with scan identity, image IDs, processing commit and profile, and processing QC status. Only final imaging-included and clinically eligible runs are exported. |
| `volume_qc` | One row per acquired volume, with original volume number and elapsed time, dummy and retention flags, motion, DVARS, and the retained-series row number when applicable. |
| `fmriprep_confounds`, `denoising_design` | fMRIPrep confounds for the original acquisition and the XCP-D design after initial dummy removal, each keyed by the original volume number. |
| `run_qc`, `mriqc`, `freesurfer` | LINC run QC, numeric MRIQC measures, and structural measurements with units and source files. |
| `atlas-<atlas>/roi_timeseries` | One row per retained volume, with its original volume and time, followed by BOLD values in matrix column order. |
| `atlas-<atlas>/roi_features` | One row per ROI in matrix order, with atlas labels, ALFF, ReHo, and the proportion of the parcel covered. |
| `atlas-<atlas>/fc.tsv` | Original XCP-D Pearson matrix with ROI labels on both axes. The 4S256Parcels matrix is 256×256. |
| `manifest.json` | Export format and SHA-256 checksums of source and exported files. |

Volume and retained row numbers are one-based, with time 0 at original volume 1. The censor flags describe each post-dummy volume. Missing values remain missing for excluded volumes or uncovered ROIs as applicable. The scan table also records QC at processing time. Review the study's [final imaging and clinical results](../../🔴07-quality-control/docs/06_00_review_cohort.md) for inclusion evidence.

## Load an atlas matrix

For RDS, the run's atlas folder contains `analysis.rds` with each table as a data frame and `fc` as a numeric matrix with dimension names. The scan index for the pair remains `scans.tsv`. From an atlas folder, read the RDS data or load the FC TSV directly in Python.

```r
result <- readRDS("analysis.rds")
dim(result$fc)
head(result$volume_qc)
```

```python
import pandas as pd

fc = pd.read_csv("fc.tsv", sep="\t", index_col=0, na_values=["n/a"], float_precision="round_trip")
```

For Parquet, run this from the corresponding Parquet atlas folder.

```python
import pandas as pd

roi_time_series = pd.read_parquet("roi_timeseries.parquet")
```

## Scalar summaries from historical archives

This utility reads older offloaded archives for manual review. For current studies and merged cohorts, use the [Step 8 Run command](../README.md#run).

From `RS-fMRI+T1/`, use the [manual paths](../../🔴00-installation/docs/00_02_manual_setup.md#paths-for-a-manual-run). Set `--archive-root` to the parent of participant folders with verified pair receipts. Choose a separate file for `--status`.

```sh
python support/workflow/00_03_inspect_pipeline.py export-results \
  --archive-root "$DATA/archive" --status "$RESULTS/metrics-status.json"
```

Add `--watch` to scan every 120 seconds. The [summary script](../code/_05_03_summarize_scans.py) writes `metrics.csv`, `metrics.tsv`, `metrics_dictionary.csv`, `export_manifest.json` and `index.html` in each eligible pair’s `results/` folder.

Open `index.html` for FreeSurfer volumes and thickness, imaging QC, regional ReHo, ALFF, coverage and report links. Missing values remain NA. Time series and matrices stay in their original files.

## Sources

[Fischl et al. (2002)](https://pubmed.ncbi.nlm.nih.gov/11832223/) · [Fischl and Dale (2000)](https://doi.org/10.1073/pnas.200033797) · [Zang et al. (2004)](https://doi.org/10.1016/j.neuroimage.2003.12.030) · [Zang et al. (2007)](https://doi.org/10.1016/j.braindev.2006.07.002) · [Mehta et al. (2024)](https://doi.org/10.1162/imag_a_00257) · [export evidence record](../../support/docs/00_09_stage_evidence.md#stage-12)
