# 🟥 Step 4B · Run options

In the [Run block](../README.md#run), set the two absolute paths. For each optional setting, remove the leading `#` and edit the value. Paste the whole block into Terminal. The lines beginning with `set -- "$@"` add options to the Python command at the end.

## 🟩 Preview automatic scheduling

Leave `--max-jobs` and `--jobs` commented. Uncomment only `--dry-run` and run the entire block. Step 4B uses the available CPUs and RAM to plan how many pairs can run at once. It checks free disk space before starting each pair.

The preview shows the planned job count and the CPUs and GiB per job. On a first run, Step 4B starts with one pair to measure resource use. It can then start more pairs as resources allow.

## 🟩 Preview up to two concurrent pairs

Enable both lines in the Run block. Check the selected pairs and memory per job. The two slots are shared across participants. When two participants each have a pending pair, Step 4B can process both at once. Comment out only `--dry-run` and rerun the block to start processing.

```sh
set -- "$@" --dry-run
set -- "$@" --max-jobs 2
```

## 🟩 Options

| Option | When to use it |
|---|---|
| `--bids` | The Run block reads `Step03_BIDS`. Set `PREVIOUS_STEP` to the actual [Step 3 folder name](03_00_preprocess.md#input-paths). |
| `--step-dir` | The Run block writes participant folders under `Step04B_preprocessing-fMRIPrep`. Set `STEP_NAME` for a custom output folder. Each participant keeps receipts, logs, locks and execution derivatives in `<PTID>/.execution/Step04B/`. The first participant in each queue stores its shared [resource schedule](03_12_script_reference.md#resource-limits). |
| `--license` | Override `$ADNI_WORK_DIR/license.txt`. |
| `--slice-timing-correction off` | Skip slice timing correction. Default · `on`. |
| `--epi-correction off` | Skip SyN distortion correction. Default · `on`. [Correction table](03_00_preprocess.md#correction-table) |
| `--max-cpus 8` | Cap total CPU use at 8 cores. |
| `--max-memory-gib 32` | Cap total memory at 32 GiB. |
| `--max-jobs 2` | Cap [automatic scheduling](03_12_script_reference.md#resource-limits) at two pairs. |
| `--jobs 2` | Request two concurrent pairs across the selected participants. Each worker needs at least one CPU and 8 GiB. |
| `--dry-run` | Preview inputs and resources without starting imaging jobs. |
| `--help` | Print usage and exit. |
| `--cleanup-fmriprep-work` | Delete fMRIPrep work only. |
| `--cleanup-work` | Delete MRIQC and fMRIPrep work. |

Choose at most one job limit and one [cleanup option](03_00_preprocess.md#cleanup-work). **Cleanup permanently deletes work files** for sessions verified and published in this run.

[Resume](03_00_preprocess.md#resume) with the same study and output folder. Step 4B reuses saved inputs and corrections. Repeat any cleanup option.
