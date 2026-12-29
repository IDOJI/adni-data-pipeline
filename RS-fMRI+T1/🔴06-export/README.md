# 🟥 Step 6 · Export tables and connectivity matrices

## 🟩 Purpose

Optionally export successful runs as TSV tables and labelled functional connectivity matrices.

## 🟩 Input

`03-imaging/processed-pairs.json`, the XCP-D results and `metadata/bids_session_mapping.tsv`.

<a id="run"></a>

## 🟩 Run

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴06-export/code/05_00_export.py" "$ADNI_WORK_DIR"
```

<a id="output"></a>

## 🟩 Output

Under `03-imaging/analysis/<config-id>/tsv/`, use each pair’s `scans.tsv` to [locate successful runs](docs/05_01_load_analysis_outputs.md). Check that both axes of `fc.tsv` follow the ROI order.

## 🟩 Next

[Step 7](../🔴07-quality-control/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
