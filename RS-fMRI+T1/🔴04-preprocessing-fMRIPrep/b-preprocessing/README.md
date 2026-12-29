# 🟥 Step 4B · Preprocess fMRI

## 🟩 Purpose

Run MRIQC and fMRIPrep on BOLD–T1w pairs marked ready in Step 4A to produce quality measures, preprocessed images and confounds.

## 🟩 Input

[Step 4A binding receipt and verified inputs](docs/03_00_preprocess.md#input-paths), `license.txt` and the [MRIQC and fMRIPrep images](../../🔴00-installation/docs/00_01_software.md#docker-images). Both tools use the TemplateFlow defaults in their own images.

<a id="run"></a>

## 🟩 Run

Choose one command before starting.

### 🟨 Keep temporary files (default)

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py" "$ADNI_WORK_DIR"
```

<a id="cleanup-work"></a>

### 🟨 Free disk space after each session

**[`--cleanup-fmriprep-work`](docs/03_00_preprocess.md#cleanup-work) permanently deletes only the session’s temporary fMRIPrep files after its published outputs pass verification.** Step 4B keeps MRIQC work, reports and preprocessed images. Repeat the option when resuming.

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py" "$ADNI_WORK_DIR" --cleanup-fmriprep-work
```

<a id="output"></a>

## 🟩 Output

Compare `pairs` in [`03-imaging/preprocessed-pairs.json`](docs/03_00_preprocess.md#pair-archives) with the selected `PREPROCESSING_READY` sessions. Check alignment and masks in the reports under `derivatives/fmriprep/`.

## 🟩 Next

[Step 5](../../🔴05-postprocessing-XCP-D/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
