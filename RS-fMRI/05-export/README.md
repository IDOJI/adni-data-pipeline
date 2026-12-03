# 🟥 05 · Export analysis tables and connectivity matrices

## 🟩 Overview

Export scan, volume and ROI tables from completed stage 04 results. Each Pearson FC matrix keeps its ROI labels on both axes.

## 🟩 Set local paths

Set `REPO` to your code checkout. Set `ADNI_WORK_DIR` to the same private work folder used in stage 01 (the folder containing `01-selection/`). Run the blocks in the same terminal.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
BIDS="$ADNI_WORK_DIR/02-bids/rawdata"
RSFMRI="$REPO/RS-fMRI"
[ -e "$REPO/.git" ] || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
```

On first use, [install the Python environment](../support/docs/00_03_installation.md#install-the-python-environment) and [set up the study folder](../support/docs/00_04_setup.md#choose-a-home-for-your-data).

## 🟩 Export the tables

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/05-export/code/05_00_export.py" "$BIDS"
```

## 🟩 Load tables and FC matrices

Find the tables and `fc.tsv` under `03-imaging/analysis/<config-id>/tsv/` in your study. Add `--format rds` for R data frames and a named numeric FC matrix. [Loading examples](docs/05_01_load_analysis_outputs.md)

[Code](code/) · [Guide](docs/05_00_export.md)
