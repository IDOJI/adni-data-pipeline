# Trace the export workflow

[Run Step 6](../README.md#run) · [Scripts](../code/)

## Export a pair

The dispatcher starts the exporter, which reuses two XCP-D helpers and calls R for RDS files. [Check the exported files and load a matrix](05_01_load_analysis_outputs.md)

[![05_00 calls the shared dispatcher, which invokes 05_01. The exporter uses helpers from 05_03 and calls 05_02 for RDS.](../../../.github/diagrams/05_00_code_export.png)](../../../.github/diagrams/05_00_code_export.png)

[Mermaid source](../../../.github/diagrams/05_00_code_export.mmd) · [Shared dispatcher](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/_03_01_imaging.py)
