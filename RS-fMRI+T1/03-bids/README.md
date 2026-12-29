# Step 3 · Build BIDS and verify pairs

## Purpose

Create one BIDS session per BOLD–T1w pair and verify both images against the selection.

## Input

The [Step 1 selection](../01-selection/README.md#output) and the [Step 2 NIfTI and JSON files](../02-dicom-to-nifti/README.md#output) in the same study folder.

## Run

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" convert &&
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" bind
```

## Output

Check the [sessions in `bids/`](docs/02_00_prepare_bids.md#session-layout) and `PREPROCESSING_READY` in the reported `04.epi-execution-manifest.csv`. If no pair qualifies, [check the blockers](docs/02_08_verify_image_pairs.md#read-the-decision) before retrying.

## Next

[Step 4](../04-preprocessing/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
