# Stage 12 — Analysis data and scalar summaries

## Analysis data from a completed study

Run from the `RS-fMRI/` directory after stage 04 completes. The exporter verifies the published MRIQC and fMRIPrep identities, the XCP-D completion and execution records, and the recorded checksums of the XCP-D files it reads. It also checks the volume counts, censor mask, ROI order, and the Pearson matrix against the retained time series.

```sh
python 05-export/code/05_00_export.py "$STUDY"
python 05-export/code/05_00_export.py "$STUDY" --format parquet
python 05-export/code/05_00_export.py "$STUDY" --format rds
```

Choose one format or run the commands for the formats you need. The default TSV export uses the study Python environment. Parquet requires a `pyarrow` version compatible with the installed NumPy (for example, `pyarrow==20.0.0` with NumPy 1.26). RDS requires base R with `Rscript` on `PATH`. Each format has a separate directory under `03-imaging/analysis/<config-id>/<format>/<participant>/<pair>/`. Repeating a command verifies the existing bundle against its manifest. Changed sources or files cause the command to stop and preserve that bundle.

| File | Contents |
|---|---|
| `scans.tsv` or `scans.parquet` | One row per run with scan identity, image IDs, processing commit and profile, and processing QC status. Runs that failed pre-QC or had insufficient duration have a status row. |
| `volume_qc` | One row per acquired volume, with original volume number and elapsed time, dummy and retention flags, motion, DVARS, and the retained-series row number when applicable. |
| `fmriprep_confounds`, `denoising_design` | fMRIPrep confounds for the original acquisition and the XCP-D design after initial dummy removal, each keyed by the original volume number. |
| `run_qc`, `mriqc`, `freesurfer` | LINC run QC, numeric MRIQC measures, and structural measurements with units and source files. |
| `atlas-<atlas>/roi_timeseries` | One row per retained volume, with its original volume and time, followed by BOLD values in matrix column order. |
| `atlas-<atlas>/roi_features` | One row per ROI in matrix order, with atlas labels, ALFF, ReHo, and the proportion of the parcel covered. |
| `atlas-<atlas>/fc.tsv` | Original XCP-D Pearson matrix with ROI labels on both axes. The 4S256Parcels matrix is 256×256. |
| `manifest.json` | Export format and SHA-256 checksums of source and exported files. |

Successful runs have subdirectories named by `run_dir` in the scan table. Volume and retained row numbers are one-based, with time 0 at original volume 1. The censor flags describe each post-dummy volume. Missing values remain missing for excluded volumes or uncovered ROIs as applicable. The scan table records QC at processing time. Use the study's [final imaging and clinical results](../../06-quality-control/docs/06_00_review_cohort.md) to select runs for research.

For RDS, the run's atlas folder contains `analysis.rds` with each table as a data frame and `fc` as a numeric matrix with dimension names. The scan index for the pair remains `scans.tsv`. From an atlas folder, read the RDS data or load the FC TSV directly in Python.

```r
result <- readRDS("analysis.rds")
dim(result$fc)
head(result$volume_qc)
```

```python
import pandas as pd

fc = pd.read_csv("fc.tsv", sep="\t", index_col=0, na_values=["n/a"], float_precision="round_trip")
# In the Parquet export, from the same atlas folder:
roi_time_series = pd.read_parquet("roi_timeseries.parquet")
```

## Scalar summaries from offloaded archives

This command reads verified archives and writes per-pair `results/metrics.csv`, `metrics.tsv`, `metrics_dictionary.csv`, `export_manifest.json` and `index.html`.

From `RS-fMRI/`, after [setup](../../support/docs/00_03_installation.md). `--archive-root` is the parent of the participant/pair folders with verified archive receipts. The exporter writes a `results/` subfolder inside each eligible archived pair. `--status` is a separate status file you can keep in your own results directory.

```sh
python support/workflow/00_03_inspect_pipeline.py export-results \
  --archive-root "$DATA/archive" --status "$RESULTS/metrics-status.json"
```

Add `--watch` to scan for new completed archives every 120 seconds. The direct equivalent is:

```sh
python 05-export/code/05_03_summarize_scans.py \
  --archive-root "$DATA/archive" --status "$RESULTS/metrics-status.json"
```

Includes FreeSurfer volumes/thickness, S8/XCP-D QC and regional ReHo/ALFF/coverage. Open `results/index.html` for native report links. Missing values remain NA; time series and FC matrices stay in their original files. Step 11 is not required.

## Evidence and limits

Sources: [Fischl et al. (2002)](https://pubmed.ncbi.nlm.nih.gov/11832223/); [Fischl and Dale (2000)](https://doi.org/10.1073/pnas.200033797); [Zang et al. (2004)](https://doi.org/10.1016/j.neuroimage.2003.12.030); [Zang et al. (2007)](https://doi.org/10.1016/j.braindev.2006.07.002); [Mehta et al. (2024)](https://doi.org/10.1162/imag_a_00257). The [Stage 12 evidence record](../../support/docs/00_09_stage_evidence.md#stage-12) identifies the relevant answer/section and separates direct evidence from project policy and engineering controls. These references do not certify the current configuration or any individual image as analysis-ready.
