# 🟥 Step 4B · Preprocess fMRI

## 🟩 Purpose

Run MRIQC and fMRIPrep on BOLD–T1w pairs.

## 🟩 Input

- [Step 3 BIDS dataset](../../🔴03-bids/README.md#output) with participant mappings. A matching [Step 4A receipt](docs/03_00_preprocess.md#input-paths) selects approved pairs and repaired JSON files.
- [MRIQC and fMRIPrep images](../../🔴00-installation/docs/step4b_mriqc_fmriprep.md) and [FreeSurfer license](../../🔴00-installation/docs/step4b_freesurfer.md) at `$ADNI_WORK_DIR/license.txt`.

<a id="run"></a>

## 🟩 Run 💝

<a id="choose-epi-distortion-correction"></a>
<a id="choose-slice-timing-and-epi-distortion-correction"></a>
<a id="cleanup-work"></a>

Start Docker. Set `REPO` and `ADNI_WORK_DIR` to absolute paths. Run the whole block to process `Step03_BIDS/` and save results in the neighboring `Step04B_preprocessing-fMRIPrep/` folder.

**Cleanup permanently deletes work files** for sessions verified and published in this run.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step04B_preprocessing-fMRIPrep"
PREVIOUS_STEP="Step03_BIDS"

"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py" \
  "$ADNI_WORK_DIR" \
  --bids "$ADNI_WORK_DIR/$PREVIOUS_STEP" \
  --step-dir "$ADNI_WORK_DIR/$STEP_NAME"
```

To preview the plan with up to two pairs running at once, **replace the last line** with the line below and run the whole block.

`--step-dir "$ADNI_WORK_DIR/$STEP_NAME" --dry-run --max-jobs 2`

Check the selected pairs and resources. Remove `--dry-run` and rerun the block to start processing. Add other options on the same line, separated by spaces.

Both corrections start on. Turn either off independently. Choose at most one job limit and one cleanup option.

- `--bids` reads the folder named by `PREVIOUS_STEP`. Copy the Step 3 `STEP_NAME` here if you renamed it.
- `--step-dir` writes to the folder named by `STEP_NAME`. Reuse it when [resuming](docs/03_00_preprocess.md#resume).
- `--dry-run` previews the plan. Add `--max-jobs 2` to preview up to two pairs at a time.
- `--binding "$ADNI_WORK_DIR/Step04A_preparation/binding/07.binding-receipt.json"` selects a specific [Step 4A receipt](docs/03_00_preprocess.md#input-paths). Step 4B normally finds it automatically.
- `--pairs "$ADNI_WORK_DIR/keys.txt"` selects a subset on the first run. Put one EPI key per line in the file.
- `--license "/path/to/license.txt"` sets a custom FreeSurfer license path.
- `--slice-timing-correction off` skips slice timing correction.
- `--epi-correction off` skips SyN distortion correction. [Correction settings and Excel table](docs/03_00_preprocess.md#correction-table)
- `--max-cpus 8` caps total CPU use at eight cores.
- `--max-memory-gib 32` caps total memory at 32 GiB.
- `--max-jobs 2` lets the scheduler run up to two pairs at once.
- `--jobs 2` requests two concurrent pairs from the first batch. [Resource limits](docs/03_12_script_reference.md#resource-limits)
- `--cleanup-fmriprep-work` deletes only fMRIPrep work files.
- `--cleanup-work` deletes MRIQC and fMRIPrep work files. [Work cleanup](docs/03_00_preprocess.md#cleanup-work)
- `--help` prints usage and exits.

[Run options and examples](docs/03_11_run_options.md)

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
