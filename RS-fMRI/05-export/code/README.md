# 🟥 05 · Analysis export code

[Run the export](../README.md#export-the-tables)

## 🟩 Scripts

| Script | Role |
|---|---|
| [05_00_export.py](05_00_export.py) | Start the study export from the BIDS path. |
| [05_01_analysis_tables.py](05_01_analysis_tables.py) | Extract motion and ROI tables and verify each labelled Pearson FC matrix against its time series. |
| [05_02_analysis_rds.R](05_02_analysis_rds.R) | Save R data frames and a numeric FC matrix with ROI names on both axes. |
| [05_03_summarize_scans.py](05_03_summarize_scans.py) | Summarize each archived run and link its imaging reports. |
