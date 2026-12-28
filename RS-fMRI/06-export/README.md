# 🟥 Step 6 · Export analysis tables and connectivity matrices

## 🟩 Purpose

Export successful runs as tables and labelled functional connectivity (FC) matrices for inspection. Study inclusion still requires Step 7.

<a id="input"></a>

## 🟩 Required inputs

Use [Step 5](../05-postprocessing/README.md) outputs and their `03-imaging/processed-pairs.json` record. Keep the session mapping in the study folder.

<a id="run"></a>

## 🟩 Run

[Set up Python](../support/docs/00_03_installation.md#install-the-python-environment) once. Use the same [study folder](../support/docs/00_04_setup.md) throughout. These defaults preserve paths already set in this terminal.

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
```

<a id="export-the-tables"></a>

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/06-export/code/05_00_export.py" "$ADNI_WORK_DIR"
```

For typed tables, install `pyarrow` in the study environment and add `--format parquet`. For R data frames and a named numeric FC matrix, install Rscript and add `--format rds`.

<a id="results"></a>

## 🟩 Expected outputs

Open `03-imaging/analysis/<config-id>/tsv/` for the default export. Use each pair’s `scans.tsv` to find the run’s volume and ROI tables and its `fc.tsv` matrix. [Loading examples](docs/05_01_load_analysis_outputs.md)

## 🟩 Verify

Match the session to the Step 1 Image IDs and check that the row and column labels in `fc.tsv` agree with the ROI order. Keep exported runs separate from the reviewed analysis cohort.

## 🟩 Next step

[Step 7 · Review imaging and clinical eligibility](../07-quality-control/README.md) uses the completed runs directly.

<a id="code-and-guides"></a>

# 🟥 References

[Code](code/) · [Stage guide](docs/05_00_export.md) · [All guides](docs/)
