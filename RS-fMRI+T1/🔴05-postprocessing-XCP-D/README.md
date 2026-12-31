# 🟥 Step 5 · Denoise fMRI and compute connectivity with XCP-D

## 🟩 Purpose

Use XCP-D to denoise Step 4B BOLD runs and compute regional signals and connectivity.

## 🟩 Input

- [Step 4B participant folders](docs/04_00_postprocess.md#input) with verified fMRIPrep sessions and execution records.
- [XCP-D image](../🔴00-installation/docs/step5_xcpd.md)

<a id="run"></a>

## 🟩 Run 💝

- [Run options](docs/04_00_postprocess.md#input-paths)
- [XCP-D settings](docs/04_00_postprocess.md#pipeline-settings)
- [Resource limits](docs/04_00_postprocess.md#resources)
- [Work cleanup](docs/04_00_postprocess.md#cleanup-work)

<a id="cleanup-work"></a>

Start Docker and set absolute paths for `REPO` and `ADNI_WORK_DIR`. Remove `#` from the options you need. **Cleanup permanently deletes new work files.**

Step 5 shares CPU, memory and job limits across participants. Leave the resource options commented for automatic scheduling. After the first run passes validation, XCP-D can process several participants at once. Use `--dry-run` to preview the plan or `--max-jobs 2` to limit the whole study to two concurrent runs.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step05_postprocessing-XCP-D"
PREVIOUS_STEP="Step04B_preprocessing-fMRIPrep"

(
  export REPO ADNI_WORK_DIR STEP_NAME PREVIOUS_STEP
  /bin/sh -c '
  set --

  # Input and output folders
  # set -- "$@" --preprocessing-dir "$ADNI_WORK_DIR/$PREVIOUS_STEP"
  # set -- "$@" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"

  # XCP-D pipeline settings
  # set -- "$@" --license "$ADNI_WORK_DIR/license.txt"
  # set -- "$@" --templateflow "$ADNI_WORK_DIR/templateflow"

  # Computing resources (automatic by default)
  # set -- "$@" --max-cpus 8
  # set -- "$@" --max-memory-gib 32
  # set -- "$@" --max-jobs 2

  # Preview with --dry-run, then comment it out to process
  # set -- "$@" --dry-run
  # set -- "$@" --cleanup-xcpd-work

  # set -- "$@" --help

  "$REPO/RS-fMRI+T1/.venv/bin/python" \
    "$REPO/RS-fMRI+T1/🔴05-postprocessing-XCP-D/code/04_00_postprocess.py" \
    "$ADNI_WORK_DIR" "$@"
  '
)
```

### 🟨 Read live progress

The cyan heading identifies Step 5. Check the participant ID, Step 4B input, work folder and results folder. After pre-QC, each purple session heading shows the selected fMRIPrep BOLD image, confounds TSV and run output folder. The final summary links to the review table, receipt and published derivatives.

The terminal times resource waits, preparation, container execution, input checks, output validation and publication. During XCP-D processing it shows the latest reported workflow node and log activity for each run. The time beside a log update measures how long ago the message changed. Several nodes can run at once. The percentage counts finished runs, so one long run can remain at 0% until it finishes.

<a id="output"></a>

## 🟩 Output

### 🟨 Folder Tree

```text
$ADNI_WORK_DIR/Step05_postprocessing-XCP-D/
└── 999_S_0001/
    ├── 999_S_0001_postprocessing.json
    ├── .execution/Step05/             # Local receipts, logs, work and verified derivatives
    └── sessions/EPII801449T1I902451/
        ├── pre_qc.json
        ├── archive_ready.json
        └── runs/<run-key>/xcp_d/
            ├── sub-999S0001.html
            ├── …_executive_summary.html
            ├── sourcedata/atlases/
            └── sub-999S0001/ses-<pair>/func/
                ├── …_desc-denoised_bold.nii.gz
                ├── …_desc-linc_qc.tsv
                ├── …_stat-mean_timeseries.tsv
                └── …_stat-pearsoncorrelation_relmat.tsv
```

Check `<PTID>_postprocessing.json` for run status. Older runs keep `subject.json` for retries. Only successful runs publish `xcp_d/` with regional signals and connectivity.

Each run's `software` includes its Step 4B inputs and, when launched, XCP-D. Read the actual program version separately from the image tag and SHA-256. Docker versions belong to the corresponding launch. If the XCP-D digest has multiple local tags, `image.tags` lists them and `image.tag` is `null`.

[Detailed example](../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_13_participant_output_tree.md#step5-tree) · [Print your full tree](../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_13_participant_output_tree.md#local-tree)

[Restart a participant](docs/04_00_postprocess.md#restart)

## 🟩 Next

[Step 6](../🔴06-archive-merge/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
