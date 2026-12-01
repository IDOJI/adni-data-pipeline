# 05 · Export analysis data

```sh
python 05-export/code/05_00_export.py "$STUDY"
```

Read `$STUDY/03-imaging/analysis/<config-id>/tsv/`. Each pair has a scan index. Successful runs include volume-level motion and censoring, retained ROI time series, regional features and a labelled `fc.tsv` matrix. Use `--format parquet` or `--format rds` for typed data frames. RDS also preserves the FC matrix and its row and column names. [File layout and loading examples](05_01_load_analysis_outputs.md)

## Scripts

<a id="script-origins"></a>

<!-- scripts -->
| Order | Code | Task | Input | Output | Source |
|---|---|---|---|---|---|
| 05.00 | [05_00_export.py](../code/05_00_export.py) | Export verified analysis tables and labelled FC matrices. | Completed XCP-D study | Analysis tables and FC | Project |
| 05.01 | [05_01_analysis_tables.py](../code/05_01_analysis_tables.py) | Extract motion, ROI, FC and FreeSurfer data. | Verified runs and derivatives | Labelled tables and matrices | Project |
| 05.02 | [05_02_analysis_rds.R](../code/05_02_analysis_rds.R) | Serialize tables and labelled FC matrices for R. | Extracted tables and FC | R data frames and matrix | Project |
| 05.03 | [05_03_summarize_scans.py](../code/05_03_summarize_scans.py) | Summarize archived scans and link their reports. | Completed archives | Metrics and report index | Project |
<!-- /scripts -->

[All stage guides](./)
