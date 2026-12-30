# 🟥 Step 4B · Run options

In the [Run block](../README.md#run), remove `#` from each option you want and edit its value. Run the whole block.

## 🟩 Preview up to two concurrent pairs

Enable both lines. Check the selected pairs and memory per job. Comment out only `--dry-run` to start processing.

```sh
set -- "$@" --max-jobs 2
set -- "$@" --dry-run
```

## 🟩 Options

| Option | When to use it |
|---|---|
| `--bids` | Set `PREVIOUS_STEP` to select a [Step 3 dataset](03_00_preprocess.md#input-paths). Default · the only dataset in the study. |
| `--step-dir` | Set `STEP_NAME` for a custom output folder. Default · `Step04B_preprocessing-fMRIPrep`. |
| `--binding` | Pick a matching Step 4A `07.binding-receipt.json`. |
| `--pairs` | Select a subset on the first run. Put one EPI key per line in `keys.txt`, e.g. `999_S_9999:2020-01-01:I901234`. |
| `--license` | Override `$ADNI_WORK_DIR/license.txt`. |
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
