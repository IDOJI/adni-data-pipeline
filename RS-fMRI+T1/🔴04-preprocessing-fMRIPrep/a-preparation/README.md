# 🟥 Step 4A · Prepare inputs for preprocessing

## 🟩 Purpose

Recover missing BOLD metadata from verified sources and decide which BOLD–T1w pairs are ready for preprocessing.

## 🟩 Input

Use the [Step 3 dataset](../../🔴03-bids/README.md#output) or the [BIDS dataset rebuilt from participant ZIPs](../../🔴06-archive-merge/docs/06_00_archive.md#reprocess-from-participant-zips). Both include the images, participant mappings, `dataset_description.json` and `adni_verification.json`.

<a id="run"></a>

## 🟩 Run

Use the same `BASE_DIR`. Set `STEP_NAME` before the first run and keep it for retries.

After a ZIP merge, replace the `ADNI_WORK_DIR` line below with `ADNI_WORK_DIR="/path/to/adni-work/Reprocess"`, using the output folder from Step 6. Step 4A finds `bids/` and checks each session against its own batch records. If the study has several BIDS folders, append `--bids "$ADNI_WORK_DIR/Step03"` with the folder you want to use.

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

Keep the BIDS dataset and the entire binding folder (`Step04A/binding/` by default) in place. Step 4B reads `07.binding-receipt.json` and rechecks the files it lists.

### 🟨 Check pair readiness

In `04.epi-execution-manifest.csv`, look for `PREPROCESSING_READY=True` and [review any holds](docs/02_08_verify_image_pairs.md#read-the-decision).

## 🟩 Next

[Step 4B](../b-preprocessing/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
