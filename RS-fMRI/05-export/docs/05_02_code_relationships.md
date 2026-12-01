# 🟥 Analysis export code relationships

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project · Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

## 🟩 Export analysis data

The shared dispatcher runs the export. The exporter reuses two helpers from 05_03 and invokes R for RDS output.

| Script | Role | Output |
|---|---|---|
| <a id="script-05-00"></a>[05_00](../code/05_00_export.py) | Start the study export from the BIDS path. | Analysis tables and FC |
| <a id="script-05-01"></a>[05_01](../code/05_01_analysis_tables.py) | Extract motion and ROI tables and verify each labelled Pearson FC matrix against its time series. | Labelled tables and matrices |
| <a id="script-05-02"></a>[05_02](../code/05_02_analysis_rds.R) | Save R data frames and a numeric FC matrix with ROI names on both axes. | R data frames and matrix |
| <a id="script-05-03"></a>[05_03](../code/05_03_summarize_scans.py) | Summarize each archived run and link its imaging reports. | Metrics and report index |

[![05_00 calls the shared dispatcher, which invokes 05_01. The exporter uses helpers from 05_03 and calls 05_02 for RDS.](../../../.github/diagrams/05_00_code_export.png)](../../../.github/diagrams/05_00_code_export.png)

[Mermaid source](../../../.github/diagrams/05_00_code_export.mmd) · [Shared dispatcher](../../03-preprocessing/code/sessionwise_preprocessing/03_01_imaging.py)

[Code index](../code/README.md) · [Run the export](../README.md#export-the-tables) · [Script inputs and outputs](05_00_export.md)
