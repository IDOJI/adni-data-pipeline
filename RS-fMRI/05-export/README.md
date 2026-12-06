# 🟥 05 · Export analysis tables and connectivity matrices

<a id="input"></a>

## 🟩 Input

Use completed XCP-D runs in the study and their `03-imaging/processed-pairs.json` records.

<a id="run"></a>

## 🟩 Run

Set `REPO` and `ADNI_WORK_DIR` to your local paths and run the blocks in the same terminal. On a new checkout, [install the Python environment](../support/docs/00_03_installation.md#install-the-python-environment) after cloning.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
BIDS="$ADNI_WORK_DIR/02-bids/rawdata"
RSFMRI="$REPO/RS-fMRI"
[ -e "$REPO/.git" ] || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
```

<a id="export-the-tables"></a>

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/05-export/code/05_00_export.py" "$BIDS"
```

Add `--format parquet` for typed tables or `--format rds` for R data frames and a named numeric FC matrix. RDS export requires Rscript.

<a id="results"></a>

## 🟩 Results

Open `03-imaging/analysis/<config-id>/tsv/` for the default export. Use each pair’s `scans.tsv` to find the run’s volume and ROI tables and its `fc.tsv` matrix, with ROI labels on both axes. [Loading examples](docs/05_01_load_analysis_outputs.md)

## 🟩 Code and guides

[Code](code/) · [Stage guide](docs/05_00_export.md) · [All guides](docs/)
