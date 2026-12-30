# 🟥 Step 5 · Denoise fMRI and compute connectivity with XCP-D

## 🟩 Purpose

Use XCP-D to denoise eligible BOLD runs and compute regional measures and functional connectivity.

## 🟩 Input

Use the [Step 4B participant folders](docs/04_00_postprocess.md#input) under `Step04B_preprocessing-fMRIPrep/`. Step 5 reads verified fMRIPrep sessions and execution records from the study. Load the [XCP-D image](../🔴00-installation/docs/step5_xcpd.md) before running Step 5.

<a id="run"></a>

## 🟩 Run 💝

[Run options](docs/04_00_postprocess.md#input-paths) · [XCP-D settings](docs/04_00_postprocess.md#pipeline-settings) · [Resource limits](docs/04_00_postprocess.md#resources) · [Work cleanup](docs/04_00_postprocess.md#cleanup-work)

<a id="cleanup-work"></a>

Set `REPO` and `ADNI_WORK_DIR`. Uncomment only the options you need, including the path options if you change the folder names. Leave the CPU and memory options commented to share available resources across XCP-D jobs. **Cleanup permanently deletes new XCP-D work files after each verified session.**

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

  # Run controls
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

This example follows the same visit through one successful XCP-D run with the default NIfTI and 4S256Parcels settings. The run key ends in a hash of the run identity. The tree shows the files used for QC and export. XCP-D can also write figures, logs, sidecars and other derivatives. The location of `xcp_d.toml` can vary. [Print the full output tree for your participant](../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_13_participant_output_tree.md#local-tree) using `STEP_NAME="Step05_postprocessing-XCP-D"`.

```text
$ADNI_WORK_DIR/
└── Step05_postprocessing-XCP-D/
    └── 999_S_0001/
        ├── subject.json
        └── sessions/
            └── EPII801449T1I902451/
                ├── archive_ready.json
                ├── pre_qc.json
                └── runs/
                    └── sub-999S0001_ses-EPII801449T1I902451_task-rest-8cc784e232/
                        └── xcp_d/
                            ├── dataset_description.json
                            ├── sub-999S0001.html
                            ├── sub-999S0001_ses-EPII801449T1I902451_executive_summary.html
                            ├── xcp_d.toml
                            ├── sourcedata/
                            │   └── atlases/
                            │       └── tpl-MNI152NLin6Asym/
                            │           └── tpl-MNI152NLin6Asym_atlas-4S256Parcels_dseg.tsv
                            └── sub-999S0001/
                                └── ses-EPII801449T1I902451/
                                    └── func/
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-linc_qc.tsv
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-preproc_design.tsv
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_motion.tsv
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_outliers.tsv
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_atlas-4S256Parcels_stat-alff_bold.tsv
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_atlas-4S256Parcels_stat-coverage_bold.tsv
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_atlas-4S256Parcels_stat-mean_timeseries.tsv
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_atlas-4S256Parcels_stat-pearsoncorrelation_relmat.tsv
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_atlas-4S256Parcels_stat-reho_bold.tsv
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_desc-denoised_bold.nii.gz
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_stat-alff_boldmap.nii.gz
                                        └── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_stat-reho_boldmap.nii.gz
```

Check `subject.json` in each `Step05_postprocessing-XCP-D/<PTID>/` folder. For each successful pair, review `sessions/<pair>/pre_qc.json`, `archive_ready.json` and the output under `runs/<run-key>/xcp_d/`. Held or skipped runs have no successful XCP-D output. Step 5 receipts, logs, locks, execution derivatives and review records stay under `$ADNI_WORK_DIR/shared-metadata/imaging/Step05/` (older studies may use `metadata/`).

## 🟩 Next

[Step 6](../🔴06-archive-merge/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
