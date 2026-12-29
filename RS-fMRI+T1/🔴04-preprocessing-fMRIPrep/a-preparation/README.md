# 🟥 Step 4A · Prepare inputs for preprocessing

## 🟩 Purpose

Recover missing BOLD metadata from verified sources and decide which BOLD–T1w pairs are ready for preprocessing.

## 🟩 Input

The [Step 3 BIDS dataset](../../🔴03-bids/README.md#output), its conversion records and the [Step 1 selection and source QC](../../🔴01-selection/README.md#output).

<a id="run"></a>

## 🟩 Run

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py" "$ADNI_WORK_DIR"
```

<a id="output"></a>

## 🟩 Output

Keep `07.binding-receipt.json` in the binding folder printed by Step 4A (`metadata/binding/` by default). Legacy studies may use `02-bids/binding/`.

### 🟨 Check pair readiness

In `04.epi-execution-manifest.csv`, look for `PREPROCESSING_READY=True` and [review any holds](docs/02_08_verify_image_pairs.md#read-the-decision).

## 🟩 Next

[Step 4B](../b-preprocessing/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
