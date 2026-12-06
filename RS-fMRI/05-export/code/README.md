| Origin<br>🟢 statMIND<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [05_00_export.py](05_00_export.py) | **Default** · entry point | [Start the study export from the BIDS path.](../docs/05_00_export.md#script-05-00) |
| 🟡 | [05_01_analysis_tables.py](05_01_analysis_tables.py) | **Default** | [Extract motion and ROI tables and verify each labelled Pearson FC matrix against its time series.](../docs/05_00_export.md#script-05-01) |
| 🟡 | [05_03_summarize_scans.py](05_03_summarize_scans.py) | **Default** | [Supply archive metadata helpers to the default export and summarize archived runs on request.](../docs/05_00_export.md#script-05-03) |
| 🟡 | [05_02_analysis_rds.R](05_02_analysis_rds.R) | As needed · RDS export | [Save R data frames and a numeric FC matrix with ROI names on both axes.](../docs/05_00_export.md#script-05-02) |
