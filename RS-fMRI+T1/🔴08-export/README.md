# 🟥 Step 8 · Export eligible scans and analysis results

## 🟩 Purpose

Export only the sessions that passed both imaging QC and clinical review.

## 🟩 Input

The same study or batch parent used in Step 7, final imaging decisions, clinical inclusion audit, XCP-D results and session mapping.

<a id="run"></a>

## 🟩 Run 💝

- `REPO` — The full path to the `adni-data-pipeline/` repository from Step 0.
- `ADNI_WORK_DIR` — The full path to the study folder or batch parent used in Step 7.
- `STEP_NAME` — The folder name for the exported analysis tables and connectivity matrices. Use `Step08_export` by default and keep the same name for retries.

The command exports TSV files by default.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step08_export"

"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴08-export/code/05_00_export.py" \
  "$ADNI_WORK_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"
```

<a id="output"></a>

## 🟩 Output

Each run with `final_qc_status=include` and `INCLUSION_STATUS=eligible` has [analysis tables and FC matrices](docs/05_01_load_analysis_outputs.md) under `Step08_export/analysis/<config-id>/tsv/<PTID>/<pair>/`.

To copy the eligible NIfTI and JSON files instead, append [`--format bids`](docs/05_01_load_analysis_outputs.md#eligible-bids-images) to the Run command.

## 🟩 Next

[Step 9](../🔴09-harmonization/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
