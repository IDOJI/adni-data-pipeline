# 🟥 Step 6 · Export analysis tables and connectivity matrices

<a id="input"></a>

## 🟩 Input

Use completed XCP-D runs in the study and their `03-imaging/processed-pairs.json` records.

<a id="run"></a>

## 🟩 Run

Set the paths below and run the commands in the same terminal. The commands use the Python environment under `$REPO/RS-fMRI`. [Python setup instructions](../support/docs/00_03_installation.md#install-the-python-environment)

- **`REPO`** — the existing local `adni-data-pipeline` folder that contains `RS-fMRI/`.
- **`ADNI_WORK_DIR`** — the private study folder from Step 5. The command finds completed XCP-D runs through `03-imaging/processed-pairs.json`.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
```

<a id="export-the-tables"></a>

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/05-export/code/05_00_export.py" "$ADNI_WORK_DIR"
```

Add `--format parquet` for typed tables or `--format rds` for R data frames and a named numeric FC matrix. RDS export requires Rscript.

<a id="results"></a>

## 🟩 Results

Open `03-imaging/analysis/<config-id>/tsv/` for the default export. Use each pair’s `scans.tsv` to find the run’s volume and ROI tables and its `fc.tsv` matrix, with ROI labels on both axes. [Loading examples](docs/05_01_load_analysis_outputs.md)

## 🟩 Code and guides

[Code](code/) · [Stage guide](docs/05_00_export.md) · [All guides](docs/)
