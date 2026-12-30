# 🟥 Step 4A · Prepare inputs for preprocessing

## 🟩 Purpose

Recover missing BOLD metadata from verified sources and decide which BOLD–T1w pairs are ready for preprocessing.

## 🟩 Input

The complete [Step 3 BIDS dataset](../../🔴03-bids/README.md#output), including the BOLD and T1w files, participant mappings, `dataset_description.json` and `adni_verification.json`.

<a id="run"></a>

## 🟩 Run

Use the same `BASE_DIR`. Set `STEP_NAME` before the first run and keep it for retries.

Step 4A uses the single BIDS dataset in `ADNI_WORK_DIR`. If you have several, append `--bids "$ADNI_WORK_DIR/Step03"` with the folder you want to use.

```sh
# 1. Set the common parent directory
BASE_DIR="/path/to/parent"

# 2. Set the repository, study and output folder name
REPO="$BASE_DIR/adni-data-pipeline"
ADNI_WORK_DIR="$BASE_DIR/adni-work"
STEP_NAME="Step04A"

# 3. Check the BIDS pairs and prepare the binding
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py" \
  "$ADNI_WORK_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"
```

<a id="output"></a>

## 🟩 Output

Keep the Step 3 dataset and the entire binding folder (`Step04A/binding/` by default) in place. Step 4B reads `07.binding-receipt.json` and rechecks the files it lists.

### 🟨 Check pair readiness

In `04.epi-execution-manifest.csv`, look for `PREPROCESSING_READY=True` and [review any holds](docs/02_08_verify_image_pairs.md#read-the-decision).

## 🟩 Next

[Step 4B](../b-preprocessing/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
