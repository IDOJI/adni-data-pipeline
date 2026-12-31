# 🟥 Step 4B · Preprocess fMRI

## 🟩 Purpose

Run MRIQC and fMRIPrep on BOLD–T1w pairs.

## 🟩 Input

- [Step 3 BIDS dataset](../../🔴03-bids/README.md#output) with participant mappings. A matching [Step 4A receipt](docs/03_00_preprocess.md#input-paths) selects approved pairs and repaired JSON files.
- For a subset, copy complete `sub-*` folders into one input folder. Keep `sub-*_mapping.json` and the session files together. Include `subject.json` for older two-file inputs. Step 4B can process these folders without a root `dataset_description.json`.
- [MRIQC and fMRIPrep images](../../🔴00-installation/docs/step4b_mriqc_fmriprep.md) and [FreeSurfer license](../../🔴00-installation/docs/step4b_freesurfer.md) at `$ADNI_WORK_DIR/license.txt`.

<a id="run"></a>

## 🟩 Run 💝

<a id="choose-epi-distortion-correction"></a>
<a id="choose-slice-timing-and-epi-distortion-correction"></a>
<a id="cleanup-work"></a>

### 🟨 Start a run

Start Docker. Replace the first two paths with the full paths to the repository and your study folder. If you renamed the Step 3 folder, set `PREVIOUS_STEP` to its name. If Step 3 lives in another study, replace `"$ADNI_WORK_DIR/$PREVIOUS_STEP"` after `--bids` with its full path. Step 4B writes to the study specified by `ADNI_WORK_DIR`.

- **Run with defaults** · Paste the entire block into Terminal. Step 4B reads the BOLD–T1w pairs in `Step03_BIDS/` and saves results in `Step04B_preprocessing-fMRIPrep/`. Both corrections are on for a new run. CPU and memory are allocated automatically.
- **Use an option** · Remove only the leading `#` from the line containing that option. Keep `set -- "$@"` and edit the value if needed. Run the entire block.
- **Preview first** · Change `# set -- "$@" --dry-run` to `set -- "$@" --dry-run`. Check the planned jobs, CPUs and GiB per job. Put the `#` back and rerun the block to start processing.

Paste the whole block, including the closing quote and parenthesis. The shell inside the block handles comments even in interactive zsh. Step 4B schedules sessions across participants. All participants share the job, CPU and memory limits. Leave both job options commented for automatic scheduling. Choose at most one cleanup option. **Cleanup permanently deletes work files** for sessions verified and published in this run.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step04B_preprocessing-fMRIPrep"
PREVIOUS_STEP="Step03_BIDS"

(
  export REPO ADNI_WORK_DIR STEP_NAME PREVIOUS_STEP
  /bin/sh -c '
  set --

  # Preview only
  # set -- "$@" --dry-run

  # Use a different FreeSurfer license
  # set -- "$@" --license "$ADNI_WORK_DIR/license.txt"

  # Disable either correction
  # set -- "$@" --slice-timing-correction off
  # set -- "$@" --epi-correction off

  # Limit total resources
  # set -- "$@" --max-cpus 8
  # set -- "$@" --max-memory-gib 32

  # Automatic by default. Uncomment at most one.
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
  '
)
```

### 🟨 Read live progress

In an interactive terminal, check the participant ID, BOLD and T1w image paths, work folder and results folder before processing. Cyan rules mark the pipeline title. Purple rules separate sessions and the final summary.

The live display shows the reason for a resource wait, input preparation, intake checks, MRIQC, fMRIPrep and result verification. Each row shows its own elapsed time. The latest tool log line carries a UTC timestamp and can stay unchanged during a long computation. A running clock measures elapsed time only. The percentage counts completed sessions, so a single session can stay at 0% until it finishes. Previously completed tools are checked without rerunning them.

### 🟨 Choose options

- `--bids` reads the pairs from the Step 3 participant mappings. Step 3 reports unmatched EPIs separately in `Step03_BIDS_❌fail/`.
- `--step-dir` writes to the folder named by `STEP_NAME`. Use the same folder to [resume](docs/03_00_preprocess.md#resume).
- `--dry-run` previews the plan. Uncomment this line alone to see how many pairs Step 4B plans to run at once.
- `--license` uses a different FreeSurfer license file. Replace the example path with yours.
- `--slice-timing-correction off` skips slice timing correction.
- `--epi-correction off` skips SyN distortion correction. You can turn either correction off independently. [Correction settings and Excel table](docs/03_00_preprocess.md#correction-table)
- `--max-cpus 8` limits all jobs together to eight CPUs.
- `--max-memory-gib 32` limits all jobs together to 32 GiB of RAM. Leave both limits commented to [share all available CPUs and the memory budget](docs/03_12_script_reference.md#resource-limits) across jobs.
- `--max-jobs 2` keeps [automatic scheduling](docs/03_12_script_reference.md#resource-limits) and limits it to two pairs at once.
- `--jobs 2` requests two concurrent pairs across the selected participants. Choose only one job option.
- `--cleanup-fmriprep-work` deletes only fMRIPrep work files.
- `--cleanup-work` deletes MRIQC and fMRIPrep work files. [Work cleanup](docs/03_00_preprocess.md#cleanup-work)
- `--help` prints the available options and exits.

[Run options and examples](docs/03_11_run_options.md)

<a id="output"></a>

## 🟩 Output

Check `<PTID>_preprocessing.json` for session outcomes, settings and file hashes. Older runs keep `subject.json` when resumed.

Each published session records `software` for fMRIPrep, MRIQC and FreeSurfer. Check `version` for the program, `image.tag` and `image.sha256` for its container, and `docker` for Desktop, Engine and CLI versions at launch. FreeSurfer shares the fMRIPrep image and records its build stamp. Unavailable values are `null`.

### 🟨 Folder Tree

```text
$ADNI_WORK_DIR/Step04B_preprocessing-fMRIPrep/
└── 999_S_0001/
    ├── 999_S_0001_preprocessing.json
    ├── .execution/Step04B/             # Local receipts, logs, work and verified derivatives
    ├── images/I801449.json                 # Direct Step 3 input only
    └── sessions/EPII801449T1I902451/
        ├── pair_metadata.json
        ├── mriqc/
        │   ├── …_T1w.html
        │   ├── …_bold.html
        │   └── sub-999S0001/ses-<pair>/    # Quality metrics in anat/ and func/
        └── fmriprep/
            ├── sub-999S0001.html           # Alignment report
            ├── sourcedata/freesurfer/
            └── sub-999S0001/ses-<pair>/
                ├── anat/                   # T1w images, masks and transforms
                ├── fmap/                   # When field maps are generated
                └── func/
                    ├── …_desc-preproc_bold.nii.gz
                    ├── …_desc-confounds_timeseries.tsv
                    └── …_bold.dtseries.nii
```

Each participant has one PTID folder. Here `<pair>` is `EPII801449T1I902451`. Open the fMRIPrep HTML report to check alignment before Step 5.

[Detailed example](docs/03_13_participant_output_tree.md#step4b-tree) · [FreeSurfer files](docs/03_13_participant_output_tree.md#freesurfer) · [Print your full tree](docs/03_13_participant_output_tree.md#local-tree)

- **Step 3** · Check [image decisions](docs/03_00_preprocess.md#epi-correction) in `<PTID>/images/I801449.json`.
  - Direct runs write [`<STEP_NAME>_❌fail/failed_scans.xlsx`](docs/03_00_preprocess.md#missing-metadata-report) beside the output folder only when an enabled correction lacks required metadata.
- **Step 4A** · Follow the receipt in `Step04B_preprocessing-fMRIPrep/<PTID>/.execution/Step04B/cohort.json` to `05.execution-plans.json`.

To restart one participant, remove that participant’s entire output folder after backing it up. Removing the whole stage output resets all its participants. Rerun the same command with the previous stage available. Failure history beside the stage does not control retries. Rebuild affected downstream outputs if inputs or settings changed.

## 🟩 Next

[Step 5](../../🔴05-postprocessing-XCP-D/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
