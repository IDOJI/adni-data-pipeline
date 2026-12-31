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

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step05_postprocessing-XCP-D"
PREVIOUS_STEP="Step04B_preprocessing-fMRIPrep"

(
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
)
```

<a id="output"></a>

## 🟩 Output

### 🟨 Folder Tree

```text
$ADNI_WORK_DIR/Step05_postprocessing-XCP-D/
└── 999_S_0001/
    ├── subject.json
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

Check `subject.json` for run status. Only successful runs publish `xcp_d/` with regional signals and connectivity.

[Detailed example](../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_13_participant_output_tree.md#step5-tree) · [Print your full tree](../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_13_participant_output_tree.md#local-tree)

[Restart a participant](docs/04_00_postprocess.md#restart)

## 🟩 Next

[Step 6](../🔴06-archive-merge/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
