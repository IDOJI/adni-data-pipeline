# 🟥 03 · Preprocess fMRI with fMRIPrep

## 🟩 Overview

MRIQC checks each verified BOLD–T1w pair from stage 02. fMRIPrep writes preprocessed images, confounds and an HTML report.

## 🟩 Set local paths

Set `REPO` to your code checkout. Set `ADNI_WORK_DIR` to the same private work folder used in stage 01 (the folder containing `01-selection/`). Run the blocks in the same terminal.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
BIDS="$ADNI_WORK_DIR/02-bids/rawdata"
RSFMRI="$REPO/RS-fMRI"
[ -e "$REPO/.git" ] || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
```

On first use, [install the Python environment](../support/docs/00_03_installation.md#install-the-python-environment) and [set up the study folder](../support/docs/00_04_setup.md#choose-a-home-for-your-data).

## 🟩 Run preprocessing

Load the [MRIQC and fMRIPrep images](../support/docs/00_03_installation.md#load-the-stage-03-preprocessing-images) and provide `$ADNI_WORK_DIR/license.txt` and `$ADNI_WORK_DIR/templateflow/`.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/03-preprocessing/code/03_00_preprocess.py" "$BIDS"
```

Find each pair’s outputs in `03-imaging/results/<PTID>/<pair>/fmriprep/` within your study.

<a id="input"></a>

## 🟩 Input paths

### 🟨 Raw BIDS input

The stage 02 converter puts each scan in a `ses-YYYYMMDD` folder using that scan’s acquisition date. The binding receipt identifies the BOLD and T1w files. [License and TemplateFlow setup](../support/docs/00_03_installation.md) · [Using an external BIDS dataset](../support/docs/00_04_setup.md#external-bids)

```text
study/02-bids/
├── binding/07.binding-receipt.json
└── rawdata/                                      ← input path
    ├── dataset_description.json
    └── sub-ADNI999S9999/ses-20200101/
        ├── anat/
        │   ├── sub-ADNI999S9999_ses-20200101_run-01_T1w.nii.gz
        │   └── sub-ADNI999S9999_ses-20200101_run-01_T1w.json
        └── func/
            ├── sub-ADNI999S9999_ses-20200101_task-rest_run-01_bold.nii.gz
            └── sub-ADNI999S9999_ses-20200101_task-rest_run-01_bold.json
```

### 🟨 Paired session at `/data`

For each newly prepared pair, the runner builds `ses-EPIYYYYMMDDT1WYYYYMMDD` from the verified BOLD and T1w acquisition dates and mounts the pair read-only at `/data`. To retry a failed `T1w`-labelled session, prepare the same verified inputs in a new study folder.

| BOLD date | T1w date | Label from the two dates | Stage 03 |
|---|---|---|---|
| 2020-01-01 | 2020-01-01 | `ses-EPI20200101T1W20200101` | Mounted after verification |
| 2020-01-01 | 2020-01-02 | `ses-EPI20200101T1W20200102` | Held for cross-date review before folder creation |

```text
/data/                                             # verified same-day pair
├── dataset_description.json
└── sub-ADNI999S9999/ses-EPI20200101T1W20200101/
    ├── anat/
    │   ├── sub-ADNI999S9999_ses-EPI20200101T1W20200101_T1w.nii.gz
    │   └── sub-ADNI999S9999_ses-EPI20200101T1W20200101_T1w.json
    └── func/
        ├── sub-ADNI999S9999_ses-EPI20200101T1W20200101_task-rest_bold.nii.gz
        └── sub-ADNI999S9999_ses-EPI20200101T1W20200101_task-rest_bold.json
```

## 🟩 Processing order

[![MRIQC checks each eligible pair. fMRIPrep processes T1w and BOLD images, aligns them and publishes the verified outputs.](../../.github/diagrams/03_00_preprocessing.png)](../../.github/diagrams/03_00_preprocessing.png)

[Mermaid source](../../.github/diagrams/03_00_preprocessing.mmd)

[fMRIPrep 25.2.7 methods](https://fmriprep.org/en/25.2.7/workflows.html) · [NiPreps source](https://github.com/nipreps/fmriprep/tree/25.2.7)

## 🟩 Scripts and source

[Code](code/) · [Script table](docs/03_12_script_reference.md) · [Stage guides](docs/)

We kept 03.12 and 03.14–03.15 unchanged and adapted 03.07–03.11 and 03.13 from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
