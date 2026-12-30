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

### 🟨 Start a run

Start Docker. Replace the first two paths with the full paths to the repository and your study folder. If you renamed the Step 3 folder, set `PREVIOUS_STEP` to its name.

- **Run with defaults** · Paste the entire block into Terminal. Step 4B reads `Step03_BIDS/` and writes `Step04B_preprocessing-fMRIPrep/` beside it. Both corrections are on for a new run. CPU and memory are allocated automatically.
- **Use an option** · Remove only the leading `#` from the line containing that option. Keep `set -- "$@"` and edit the value if needed. Run the entire block.
- **Preview first** · Change `# set -- "$@" --dry-run` to `set -- "$@" --dry-run`. Check the planned jobs, CPUs and GiB per job. Put the `#` back and rerun the block to start processing.

Choose at most one job setting and one cleanup option. **Cleanup permanently deletes work files** for sessions verified and published in this run.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step04B_preprocessing-fMRIPrep"
PREVIOUS_STEP="Step03_BIDS"

(
  set --

  # Preview only
  # set -- "$@" --dry-run

  # Select inputs
  # set -- "$@" --binding "$ADNI_WORK_DIR/Step04A_preparation/binding/07.binding-receipt.json"
  # set -- "$@" --pairs "$ADNI_WORK_DIR/keys.txt"
  # set -- "$@" --license "$ADNI_WORK_DIR/license.txt"

  # Disable either correction
  # set -- "$@" --slice-timing-correction off
  # set -- "$@" --epi-correction off

  # Limit total resources
  # set -- "$@" --max-cpus 8
  # set -- "$@" --max-memory-gib 32

  # Choose one concurrency setting
  # set -- "$@" --max-jobs 2
  # set -- "$@" --jobs 2

  # Choose one cleanup scope
  # set -- "$@" --cleanup-fmriprep-work
  # set -- "$@" --cleanup-work

  # Show help and exit
  # set -- "$@" --help

  "$REPO/RS-fMRI+T1/.venv/bin/python" \
    "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py" \
    "$ADNI_WORK_DIR" \
    --bids "$ADNI_WORK_DIR/$PREVIOUS_STEP" \
    --step-dir "$ADNI_WORK_DIR/$STEP_NAME" \
    "$@"
)
```

### 🟨 Choose options

- `--bids` reads the Step 3 folder named by `PREVIOUS_STEP`.
- `--step-dir` writes to the folder named by `STEP_NAME`. Use the same folder to [resume](docs/03_00_preprocess.md#resume).
- `--dry-run` previews the plan. To preview a limit of two concurrent pairs, also uncomment `--max-jobs 2`.
- `--binding` selects a specific [Step 4A receipt](docs/03_00_preprocess.md#input-paths). Step 4B normally finds the matching receipt automatically.
- `--pairs` selects a subset on the first run. Put one EPI key per line in `keys.txt`.
- `--license` uses a different FreeSurfer license file. Replace the example path with yours.
- `--slice-timing-correction off` skips slice timing correction.
- `--epi-correction off` skips SyN distortion correction. You can turn either correction off independently. [Correction settings and Excel table](docs/03_00_preprocess.md#correction-table)
- `--max-cpus 8` limits all jobs together to eight CPUs.
- `--max-memory-gib 32` limits all jobs together to 32 GiB of RAM. Leave both limits commented to [share all available CPUs and the memory budget](docs/03_12_script_reference.md#resource-limits) across jobs.
- `--max-jobs 2` lets the scheduler run up to two pairs at once.
- `--jobs 2` requests two concurrent pairs from the first batch.
- `--cleanup-fmriprep-work` deletes only fMRIPrep work files.
- `--cleanup-work` deletes MRIQC and fMRIPrep work files. [Work cleanup](docs/03_00_preprocess.md#cleanup-work)
- `--help` prints the available options and exits.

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
