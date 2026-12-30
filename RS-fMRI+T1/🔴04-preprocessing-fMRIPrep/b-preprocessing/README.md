# 🟥 Step 4B · Preprocess fMRI

## 🟩 Purpose

Run MRIQC and fMRIPrep on BOLD–T1w pairs.

## 🟩 Input

- [Step 3 BIDS dataset](../../🔴03-bids/README.md#output) with participant mappings. A matching [Step 4A receipt](docs/03_00_preprocess.md#input-paths) selects approved pairs and repaired JSON files.
- [MRIQC and fMRIPrep images](../../🔴00-installation/docs/step4b_mriqc_fmriprep.md) and [FreeSurfer license](../../🔴00-installation/docs/step4b_freesurfer.md) at `$ADNI_WORK_DIR/license.txt`.

<a id="run"></a>

## 🟩 Run 💝

- [Run options](docs/03_11_run_options.md)
- [Correction settings and Excel table](docs/03_00_preprocess.md#correction-table)
- [Resource limits](docs/03_12_script_reference.md#resource-limits)
- [Work cleanup](docs/03_00_preprocess.md#cleanup-work)

<a id="choose-epi-distortion-correction"></a>
<a id="choose-slice-timing-and-epi-distortion-correction"></a>
<a id="cleanup-work"></a>

Start Docker and set `REPO` and `ADNI_WORK_DIR` to absolute paths. Remove `#` from each option you need. **Cleanup permanently deletes temporary files.**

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

  # Inputs and corrections (both on by default)
  # set -- "$@" --binding "$ADNI_WORK_DIR/Step04A_preparation/binding/07.binding-receipt.json"
  # set -- "$@" --pairs "$ADNI_WORK_DIR/keys.txt"
  # set -- "$@" --slice-timing-correction on
  # set -- "$@" --epi-correction on

  # Computing resources
  # set -- "$@" --max-cpus 8
  # set -- "$@" --max-memory-gib 32
  # Choose at most one job limit
  # set -- "$@" --max-jobs 2
  # set -- "$@" --jobs 2

  # Preview with --dry-run, then comment it out to process
  # set -- "$@" --license "$ADNI_WORK_DIR/license.txt"
  # set -- "$@" --dry-run
  # Optional cleanup after verification (choose one)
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

- Compare [published pairs](docs/03_00_preprocess.md#pair-archives) in `preprocessed-pairs.json` with the plan. Check alignment, masks and corrections in `derivatives/fmriprep/`.
- **Step 3** · Check [image decisions](docs/03_00_preprocess.md#epi-correction) in `images/I901234.json`.
  - Direct runs write [`<STEP_NAME>_❌fail/failed_scans.xlsx`](docs/03_00_preprocess.md#missing-metadata-report) beside the output folder only when an enabled correction lacks required metadata.
- **Step 4A** · Check the receipt in `cohort.json` and its `05.execution-plans.json`.

## 🟩 Next

[Step 5](../../🔴05-postprocessing-XCP-D/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
