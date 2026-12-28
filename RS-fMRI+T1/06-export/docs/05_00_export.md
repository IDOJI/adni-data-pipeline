# 05 · Export analysis tables and connectivity matrices

[Run this stage](../README.md)

Read `$ADNI_WORK_DIR/03-imaging/analysis/<config-id>/tsv/`. Each pair has a scan index. Successful runs include volume-level motion and censoring, retained ROI time series, regional features and a labelled `fc.tsv` matrix. Use `--format parquet` or `--format rds` for typed data frames. RDS also preserves the FC matrix and its row and column names. [File layout and loading examples](05_01_load_analysis_outputs.md)

[Script roles, inputs and outputs](../code/README.md)

## 🟩 Code relationships

Yellow nodes show project scripts. Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

### 🟨 Export analysis data

The shared dispatcher runs the export. The exporter reuses two helpers from 05_03 and invokes R for RDS output.

[![05_00 calls the shared dispatcher, which invokes 05_01. The exporter uses helpers from 05_03 and calls 05_02 for RDS.](../../../.github/diagrams/05_00_code_export.png)](../../../.github/diagrams/05_00_code_export.png)

[Mermaid source](../../../.github/diagrams/05_00_code_export.mmd) · [Shared dispatcher](../../04-preprocessing/code/sessionwise_preprocessing/_03_01_imaging.py)

[All stage guides](./)
