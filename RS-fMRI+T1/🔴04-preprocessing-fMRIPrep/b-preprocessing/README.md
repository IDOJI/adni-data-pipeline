# 🟥 Step 4B · Preprocess fMRI

## 🟩 Purpose

Run MRIQC and fMRIPrep on Step 3 BOLD–T1w pairs to produce quality measures, preprocessed images and confounds.

## 🟩 Input

Use the [Step 3 BIDS dataset](../../🔴03-bids/README.md#output) with its participant mappings, NIfTI images and JSON sidecars. If a matching [Step 4A receipt](docs/03_00_preprocess.md#input-paths) exists, Step 4B uses its approved pairs and any repaired JSON copies.

Keep the [FreeSurfer license](../../🔴00-installation/docs/step4b_freesurfer.md) at `$ADNI_WORK_DIR/license.txt` and install the [MRIQC and fMRIPrep images](../../🔴00-installation/docs/step4b_mriqc_fmriprep.md).

<a id="run"></a>

## 🟩 Run 💝

[Run options](docs/03_11_run_options.md) · [Correction settings and Excel table](docs/03_00_preprocess.md#correction-table) · [Resource limits](docs/03_12_script_reference.md#resource-limits) · [Work cleanup](docs/03_00_preprocess.md#cleanup-work)

<a id="choose-epi-distortion-correction"></a>
<a id="choose-slice-timing-and-epi-distortion-correction"></a>
<a id="cleanup-work"></a>

Set `REPO` and `ADNI_WORK_DIR`. Uncomment only the options you need, including the path options if you change the folder names. Both corrections default to `on` for new runs. **Cleanup permanently deletes temporary files after each verified session.**

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step04B_preprocessing-fMRIPrep"
PREVIOUS_STEP="Step03_BIDS"

(
  set --

  # Input and output folders
  # set -- "$@" --bids "$ADNI_WORK_DIR/$PREVIOUS_STEP"
  # set -- "$@" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"

  # Preprocessing workflow and corrections
  # set -- "$@" --binding "$ADNI_WORK_DIR/Step04A_preparation/binding/07.binding-receipt.json"
  # set -- "$@" --pairs "$ADNI_WORK_DIR/keys.txt"
  # set -- "$@" --slice-timing-correction on
  # set -- "$@" --epi-correction on

  # Computing resources
  # set -- "$@" --max-cpus 8
  # set -- "$@" --max-memory-gib 32
  # Choose one job limit
  # set -- "$@" --max-jobs 2
  # set -- "$@" --jobs 2

  # Run controls
  # set -- "$@" --license "$ADNI_WORK_DIR/license.txt"
  # set -- "$@" --dry-run
  # Choose one cleanup option to delete temporary files
  # set -- "$@" --cleanup-fmriprep-work
  # set -- "$@" --cleanup-work

  # set -- "$@" --help

  "$REPO/RS-fMRI+T1/.venv/bin/python" \
    "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py" \
    "$ADNI_WORK_DIR" "$@"
)
```

<a id="output"></a>

## 🟩 Output

For a direct Step 3 run, open `Step04B_preprocessing-fMRIPrep/images/I901234.json` for BOLD image I901234. Each [image record](docs/03_00_preprocess.md#epi-correction) lists its batch, paired T1w, timing, phase-encoding direction and correction decision. Skipped images have their own records even when every session is skipped.

For a run using Step 4A, check `cohort.json` for the selected receipt and `05.execution-plans.json` in its folder for each image and JSON path.

Compare the published `pairs` in [`preprocessed-pairs.json`](docs/03_00_preprocess.md#pair-archives) with the planned sessions. Check the correction method, alignment and masks in the reports under `Step04B_preprocessing-fMRIPrep/derivatives/fmriprep/`.

## 🟩 Next

[Step 5](../../🔴05-postprocessing-XCP-D/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
