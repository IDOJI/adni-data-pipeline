# 🟥 Step 8 · Scripts

| Origin<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [05_00_export.py](05_00_export.py) | **Default** · entry point | [Export approved session images or analysis tables.](#script-05-00) |
| 🟡 | [_05_01_analysis_tables.py](_05_01_analysis_tables.py) | **Default** | [Extract motion and ROI tables and verify each labelled Pearson FC matrix against its time series.](#script-05-01) |
| 🟡 | [_05_03_summarize_scans.py](_05_03_summarize_scans.py) | **Default** | [Supply archive metadata helpers to the default export and summarize archived runs on request.](#script-05-03) |
| 🟡 | [05_02_analysis_rds.R](05_02_analysis_rds.R) | As needed · RDS export | [Save R data frames and a numeric FC matrix with ROI names on both axes.](#script-05-02) |

<a id="script-05-00"></a>

## 🟩 [05_00_export.py](05_00_export.py)

Start here after Step 7 has finalized imaging decisions and checked clinical eligibility.

Final QC and clinical eligibility → Selected BIDS sessions or analysis tables and FC.

<a id="script-05-01"></a>

## 🟩 [_05_01_analysis_tables.py](_05_01_analysis_tables.py)

Check this helper when a connectivity matrix disagrees with the regional time series or has unexpected labels.

Verified runs and derivatives → Labelled tables and matrices.

<a id="script-05-03"></a>

## 🟩 [_05_03_summarize_scans.py](_05_03_summarize_scans.py)

Use this tool when you need to locate the imaging reports for an archived run.

Completed archives → Metrics and report index.

<a id="script-05-02"></a>

## 🟩 [05_02_analysis_rds.R](05_02_analysis_rds.R)

Choose `--format rds` when you want to load the exported data directly into R.

Extracted tables and FC → R data frames and matrix.
