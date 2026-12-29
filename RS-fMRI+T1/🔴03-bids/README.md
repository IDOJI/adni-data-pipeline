# 🟥 Step 3 · Build BIDS

## 🟩 Purpose

Organize the selected BOLD and T1w images and their sidecars into one BIDS session per pair.

## 🟩 Input

The [Step 1 selection](../🔴01-selection/README.md#output) and the [Step 2 NIfTI and JSON files](../🔴02-dicom-to-nifti/README.md#output) in the same study folder.

<a id="run"></a>

## 🟩 Run

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR"
```

<a id="output"></a>

## 🟩 Output

Check that each selected pair has a [session in `bids/`](docs/02_00_prepare_bids.md#session-layout) and that `sourcedata/conversion/conversion-audit.tsv` accounts for every selected Image ID.

## 🟩 Next

[Step 4A](../🔴04-preprocessing-fMRIPrep/a-preparation/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
