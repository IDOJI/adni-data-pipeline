# 🟥 Step 4B · Preprocess fMRI

## 🟩 Purpose

Run MRIQC and fMRIPrep on BOLD–T1w pairs marked ready in Step 4A to produce quality measures, preprocessed images and confounds.

## 🟩 Input

[Step 4A binding receipt and verified inputs](docs/03_00_preprocess.md#input-paths), [FreeSurfer license](../../🔴00-installation/docs/step4b_freesurfer.md) at `$ADNI_WORK_DIR/license.txt` and the [MRIQC and fMRIPrep images](../../🔴00-installation/docs/step4b_mriqc_fmriprep.md). Both tools use the TemplateFlow defaults in their own images.

<a id="run"></a>

## 🟩 Run

Keep the Step 3 dataset and Step 4A binding folder in place. Use the same `BASE_DIR`. Set `STEP_NAME` before the first run and keep it for retries. Choose one command.

### 🟨 Keep temporary files (default)

```sh
# 1. Set the common parent directory
BASE_DIR="/path/to/parent"

# 2. Set the repository, study and output folder name
REPO="$BASE_DIR/adni-data-pipeline"
ADNI_WORK_DIR="$BASE_DIR/adni-work"
STEP_NAME="Step04B"

# 3. Run MRIQC and fMRIPrep
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py" \
  "$ADNI_WORK_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"
```

<a id="cleanup-work"></a>

### 🟨 Free disk space after each session

**[`--cleanup-fmriprep-work`](docs/03_00_preprocess.md#cleanup-work) permanently deletes only the session’s temporary fMRIPrep files after its published outputs pass verification.** Step 4B keeps MRIQC work, reports and preprocessed images. Repeat the option when resuming.

```sh
# 1. Set the common parent directory
BASE_DIR="/path/to/parent"

# 2. Set the repository, study and output folder name
REPO="$BASE_DIR/adni-data-pipeline"
ADNI_WORK_DIR="$BASE_DIR/adni-work"
STEP_NAME="Step04B"

# 3. Run MRIQC and fMRIPrep
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py" \
  "$ADNI_WORK_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME" --cleanup-fmriprep-work
```

<a id="output"></a>

## 🟩 Output

Compare `pairs` in [`Step04B/preprocessed-pairs.json`](docs/03_00_preprocess.md#pair-archives) with the selected `PREPROCESSING_READY` sessions. Check alignment and masks in the reports under `Step04B/derivatives/fmriprep/`.

## 🟩 Next

[Step 5](../../🔴05-postprocessing-XCP-D/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
