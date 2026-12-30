# 🟥 Step 8 · Export eligible scans and analysis results

## 🟩 Purpose

Export only the sessions that passed both imaging QC and clinical review.

## 🟩 Input

The same study or batch parent used in Step 7, final imaging decisions, clinical inclusion audit, XCP-D results and session mapping.

<a id="run"></a>

## 🟩 Run 💝

[Export formats](docs/05_01_load_analysis_outputs.md#choose-a-table-format) · [Eligible BIDS images](docs/05_01_load_analysis_outputs.md#eligible-bids-images) · [Check exported files](docs/05_01_load_analysis_outputs.md#find-a-successful-run)

Set the input and output folders. Choose one format per run.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step08_export"
PREVIOUS_STEP="Step07_quality-control"

(
  set --

  # Input and output folders
  set -- "$@" --review-dir "$ADNI_WORK_DIR/$PREVIOUS_STEP"
  set -- "$@" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"

  # Choose one format
  set -- "$@" --format tsv
  # set -- "$@" --format parquet
  # set -- "$@" --format rds
  # set -- "$@" --format bids

  # set -- "$@" --help

  "$REPO/RS-fMRI+T1/.venv/bin/python" \
    "$REPO/RS-fMRI+T1/🔴08-export/code/05_00_export.py" \
    "$ADNI_WORK_DIR" "$@"
)
```

- `REPO` — Repository path.
- `ADNI_WORK_DIR` — Study folder or batch parent used in Step 7.
- `PREVIOUS_STEP` / `--review-dir` — Step 7 input folder. Use the folder name from Step 7’s `STEP_NAME`.
- `STEP_NAME` / `--step-dir` — Step 8 output folder. Keep the same name for retries.
- `--format tsv` — Export tab-separated analysis tables and FC matrices by default.
- `--format parquet` — Write analysis tables in Parquet with [PyArrow](../🔴00-installation/docs/step8_pyarrow.md) and keep FC matrices in TSV.
- `--format rds` — Save tables and FC matrices in `analysis.rds` per atlas using [Rscript](../🔴00-installation/docs/step7_r.md).
- `--format bids` — Copy eligible Step 3 BOLD and paired T1w NIfTI images and JSON sidecars.
- `--help` — Show command usage and exit.

<a id="output"></a>

## 🟩 Output

Each run with `final_qc_status=include` and `INCLUSION_STATUS=eligible` has [analysis tables and FC matrices](docs/05_01_load_analysis_outputs.md) under `Step08_export/analysis/<config-id>/tsv/<PTID>/<pair>/`.

To copy the eligible NIfTI and JSON files instead, append [`--format bids`](docs/05_01_load_analysis_outputs.md#eligible-bids-images) to the Run command.

## 🟩 Next

[Step 9](../🔴09-harmonization/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
