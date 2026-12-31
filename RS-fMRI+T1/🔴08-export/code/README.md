# 🟥 Step 8 · Scripts

## 🟩 Default

Start here after Step 7 has finalized imaging decisions and checked clinical eligibility.

| Script | Description |
|---|---|
| [05_00_export.py](05_00_export.py) | Export analysis tables and connectivity matrices for eligible runs or copy the original sessions with `--format bids`. |

## 🟩 Analysis tables and scan reports

Consult these helpers to trace exported values back to the archived runs.

| Script | Description |
|---|---|
| [_05_01_analysis_tables.py](_05_01_analysis_tables.py) | Extract motion and regional time series and verify each labelled Pearson connectivity matrix against its time series. |
| [_05_03_summarize_scans.py](_05_03_summarize_scans.py) | Read archive metadata for export and index scan metrics and imaging reports on request. |

## 🟩 Optional R export

Choose `--format rds` when you want to load the exported data directly into R.

| Script | Description |
|---|---|
| [05_02_analysis_rds.R](05_02_analysis_rds.R) | Save R data frames and a numeric connectivity matrix with region names on both axes. |

[Guides](../docs/README.md)
