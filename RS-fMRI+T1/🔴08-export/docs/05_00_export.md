# Trace the export workflow

[Run Step 8](../README.md#run) · [Scripts](../code/)

## Export a pair

Step 8 checks eligibility and source hashes before copying [BIDS images](05_01_load_analysis_outputs.md#eligible-bids-images) or verifying [FC matrices](05_01_load_analysis_outputs.md#load-an-atlas-matrix) against regional time series.

[![The export command calls the analysis tables module, which reads scan metadata and calls R for RDS output.](../../../.github/diagrams/05_00_code_export.png)](../../../.github/diagrams/05_00_code_export.png)

[Mermaid source](../../../.github/diagrams/05_00_code_export.mmd) · [Export command](../code/05_00_export.py) · [Analysis tables](../code/_05_01_analysis_tables.py)
