# 05 · Export analysis tables and connectivity matrices

[Run this stage](../README.md)

Read `$ADNI_WORK_DIR/03-imaging/analysis/<config-id>/tsv/`. Each pair has a scan index. Successful runs include volume-level motion and censoring, retained ROI time series, regional features and a labelled `fc.tsv` matrix. Use `--format parquet` or `--format rds` for typed data frames. RDS also preserves the FC matrix and its row and column names. [File layout and loading examples](05_01_load_analysis_outputs.md)

## Scripts

<!-- scripts -->
| Order | Code | Task | Input | Output |
|---|---|---|---|---|
| 05.00 | <a id="script-05-00"></a>[05_00_export.py](../code/05_00_export.py) | Start the study export from the BIDS path. | Completed XCP-D study | Analysis tables and FC |
| 05.01 | <a id="script-05-01"></a>[05_01_analysis_tables.py](../code/05_01_analysis_tables.py) | Extract motion and ROI tables and verify each labelled Pearson FC matrix against its time series. | Verified runs and derivatives | Labelled tables and matrices |
| 05.02 | <a id="script-05-02"></a>[05_02_analysis_rds.R](../code/05_02_analysis_rds.R) | Save R data frames and a numeric FC matrix with ROI names on both axes. | Extracted tables and FC | R data frames and matrix |
| 05.03 | <a id="script-05-03"></a>[05_03_summarize_scans.py](../code/05_03_summarize_scans.py) | Summarize each archived run and link its imaging reports. | Completed archives | Metrics and report index |
<!-- /scripts -->

## 🟩 Code relationships

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project · Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

### 🟨 Export analysis data

The shared dispatcher runs the export. The exporter reuses two helpers from 05_03 and invokes R for RDS output.

[![05_00 calls the shared dispatcher, which invokes 05_01. The exporter uses helpers from 05_03 and calls 05_02 for RDS.](../../../.github/diagrams/05_00_code_export.png)](../../../.github/diagrams/05_00_code_export.png)

[Mermaid source](../../../.github/diagrams/05_00_code_export.mmd) · [Shared dispatcher](../../04-preprocessing/code/sessionwise_preprocessing/03_01_imaging.py)

[All stage guides](./)
