# 03.00 · Preprocess fMRI with fMRIPrep

[Run preprocessing and find the results](../README.md#run).

<a id="input"></a><a id="input-paths"></a>

## 🟩 Input paths

### 🟨 Raw BIDS input

The stage 02 converter puts each scan in a `ses-YYYYMMDD` folder using that scan’s acquisition date. The binding receipt identifies the BOLD and T1w files. [License and TemplateFlow setup](../../support/docs/00_03_installation.md) · [Using an external BIDS dataset](../../support/docs/00_04_setup.md#external-bids)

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

<a id="processing-order"></a>

## 🟩 Processing order

[![MRIQC checks each eligible pair. fMRIPrep processes T1w and BOLD images, aligns them and publishes the verified outputs.](../../../.github/diagrams/03_00_preprocessing.png)](../../../.github/diagrams/03_00_preprocessing.png)

[Mermaid source](../../../.github/diagrams/03_00_preprocessing.mmd)

[fMRIPrep 25.2.7 methods](https://fmriprep.org/en/25.2.7/workflows.html) · [NiPreps source](https://github.com/nipreps/fmriprep/tree/25.2.7)
