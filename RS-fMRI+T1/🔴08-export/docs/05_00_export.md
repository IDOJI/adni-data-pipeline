# Trace the export workflow

[Run Step 8](../README.md#run) · [Scripts](../code/)

## Export a pair

The exporter matches final imaging and clinical decisions to the completed runs. It can copy [eligible BIDS images](05_01_load_analysis_outputs.md#eligible-bids-images) or verify each connectivity matrix against its regional time series. [Check the exported files and load a matrix](05_01_load_analysis_outputs.md)

[![The export command calls the analysis tables module, which reads scan metadata and calls R for RDS output.](../../../.github/diagrams/05_00_code_export.png)](../../../.github/diagrams/05_00_code_export.png)

[Mermaid source](../../../.github/diagrams/05_00_code_export.mmd) · [Export command](../code/05_00_export.py) · [Analysis tables](../code/_05_01_analysis_tables.py)
