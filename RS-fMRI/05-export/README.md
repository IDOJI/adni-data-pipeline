# 🟥 05 · Export analysis data

## 🟩 Overview

Export scan, volume and ROI tables from completed stage 04 results. Each Pearson FC matrix keeps its ROI labels on both axes.

## 🟩 Export the tables

From `RS-fMRI/` after [setup](../support/docs/00_04_setup.md), replace the study folder in the BIDS path below.

```sh
.venv/bin/python 05-export/code/05_00_export.py "/absolute/path/to/my ADNI study/02-bids/rawdata"
```

## 🟩 Load tables and FC matrices

Find the tables and `fc.tsv` under `03-imaging/analysis/<config-id>/tsv/` in your study. Add `--format rds` for R data frames and a named numeric FC matrix. [Loading examples](docs/05_01_load_analysis_outputs.md)

[Code](code/) · [Guide](docs/05_00_export.md)
