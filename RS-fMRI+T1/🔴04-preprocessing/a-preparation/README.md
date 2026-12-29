# Step 4A · Prepare inputs for preprocessing

## Purpose

Recover missing BOLD metadata from verified sources and decide which BOLD–T1w pairs are ready for preprocessing.

## Input

The [Step 3 BIDS dataset](../../🔴03-bids/README.md#output), its conversion records and the [Step 1 selection and source QC](../../🔴01-selection/README.md#output).

## Run

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴04-preprocessing/a-preparation/code/03_00_prepare.py" "$ADNI_WORK_DIR"
```

## Output

Check for `PREPROCESSING_READY=True` in `02-bids/binding/04.epi-execution-manifest.csv`. Keep `07.binding-receipt.json` and [review any holds](docs/02_08_verify_image_pairs.md#read-the-decision).

## Next

[Step 4B](../b-preprocessing/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
