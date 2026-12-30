# 🟥 Step 4B · Run options

Append options to the last line of the [Run block](../README.md#run), after `"$ADNI_WORK_DIR/$STEP_NAME"`. Separate options with spaces and quote file paths.

## 🟩 Preview up to two concurrent pairs

Replace the first two paths and run the whole block. Check the selected pairs and memory per job. The limit applies to concurrent pairs across the full selection. Delete only `--dry-run` and rerun the block to start processing.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step04B_preprocessing-fMRIPrep"
PREVIOUS_STEP="Step03_BIDS"

"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py" \
  "$ADNI_WORK_DIR" \
  --bids "$ADNI_WORK_DIR/$PREVIOUS_STEP" \
  --step-dir "$ADNI_WORK_DIR/$STEP_NAME" --dry-run --max-jobs 2
```

## 🟩 Options

| Option | When to use it |
|---|---|
| `--bids` | The Run block reads `Step03_BIDS`. Set `PREVIOUS_STEP` to the actual [Step 3 folder name](03_00_preprocess.md#input-paths). |
| `--step-dir` | The Run block writes to `Step04B_preprocessing-fMRIPrep`. Set `STEP_NAME` for a custom output folder. |
| `--binding "$ADNI_WORK_DIR/Step04A_preparation/binding/07.binding-receipt.json"` | Pick a matching Step 4A receipt. |
| `--pairs "$ADNI_WORK_DIR/keys.txt"` | Select a subset on the first run. Put one EPI key per line in `keys.txt`, e.g. `999_S_9999:2020-01-01:I901234`. |
| `--license "/path/to/license.txt"` | Override `$ADNI_WORK_DIR/license.txt`. |
| `--slice-timing-correction off` | Skip slice timing correction. Default · `on`. |
| `--epi-correction off` | Skip SyN distortion correction. Default · `on`. [Correction table](03_00_preprocess.md#correction-table) |
| `--max-cpus 8` | Cap total CPU use at 8 cores. |
| `--max-memory-gib 32` | Cap total memory at 32 GiB. |
| `--max-jobs 2` | Cap [automatic scheduling](03_12_script_reference.md#resource-limits) at two pairs. |
| `--jobs 2` | Request two pairs from the first batch. Each worker needs at least one CPU and 8 GiB. |
| `--dry-run` | Preview inputs and resources without starting imaging jobs. |
| `--help` | Print usage and exit. |
| `--cleanup-fmriprep-work` | Delete fMRIPrep work only. |
| `--cleanup-work` | Delete MRIQC and fMRIPrep work. |

Choose at most one job limit and one [cleanup option](03_00_preprocess.md#cleanup-work). **Cleanup permanently deletes work files** for sessions verified and published in this run.

[Resume](03_00_preprocess.md#resume) with the same study and output folder. Step 4B reuses saved inputs and corrections. Repeat any cleanup option.
