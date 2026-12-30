# 🟥 Step 4A · Prepare inputs for preprocessing

## 🟩 Purpose

Before preprocessing, recover missing BOLD metadata from verified sources and hold any BOLD–T1w pair if the scans differ in scanner manufacturer or magnetic field strength, or if the number of BOLD slice timing values differs from the number of slices in the image.

## 🟩 Input

Use the [Step 3 dataset](../../🔴03-bids/README.md#output) or the [BIDS dataset rebuilt from participant ZIPs](../../🔴06-archive-merge/docs/06_00_archive.md#reprocess-from-participant-zips). Both include the images, participant mappings, `dataset_description.json` and `adni_verification.json`.

<a id="run"></a>

## 🟩 Run

- `REPO` — The full path to the `adni-data-pipeline/` repository from Step 0.
- `ADNI_WORK_DIR` — The full path to the private study folder from Step 0. After a ZIP merge, use the Step 6 output path, such as `/path/to/adni-work/Reprocess`.
- `STEP_NAME` — The folder name for the readiness checks and records used by Step 4B. Use `Step04A_preparation` by default and keep the same name for retries.

Step 4A finds `bids/` in a merged study and checks each session against its batch records. If the study has several BIDS folders, append `--bids "$ADNI_WORK_DIR/Step03_BIDS"` with the folder you want to use.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step04A_preparation"

"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py" \
  "$ADNI_WORK_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"
```

<a id="output"></a>

## 🟩 Output

Keep the BIDS dataset and the entire binding folder (`Step04A_preparation/binding/` by default) in place. Step 4B reads `07.binding-receipt.json` and rechecks the files it lists.

### 🟨 Check pair readiness

In `04.epi-execution-manifest.csv`, look for `PREPROCESSING_READY=True` and [review any holds](docs/02_08_verify_image_pairs.md#read-the-decision).

## 🟩 Next

[Step 4B](../b-preprocessing/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
