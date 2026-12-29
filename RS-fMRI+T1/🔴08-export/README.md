# 🟥 Step 8 · Export eligible scans and analysis results

## 🟩 Purpose

Export only the sessions that passed both imaging QC and clinical review.

## 🟩 Input

The study or merged cohort root, final imaging decisions, clinical inclusion audit, XCP-D results and session mapping.

<a id="run"></a>

## 🟩 Run

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴08-export/code/05_00_export.py" "$ADNI_WORK_DIR"
```

<a id="output"></a>

## 🟩 Output

Each run with `final_qc_status=include` and `INCLUSION_STATUS=eligible` has [analysis tables and FC matrices](docs/05_01_load_analysis_outputs.md) under `03-imaging/analysis/<config-id>/tsv/<PTID>/<pair>/`.

To copy the eligible NIfTI and JSON files instead, append [`--format bids`](docs/05_01_load_analysis_outputs.md#eligible-bids-images) to the Run command.

## 🟩 Next

[Step 9](../🔴09-harmonization/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
