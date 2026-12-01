# 03 · Preprocess with fMRIPrep

## Overview

MRIQC checks each verified BOLD–T1w pair from stage 02. fMRIPrep writes preprocessed images, confounds and an HTML report.

## Run preprocessing

From `RS-fMRI/` after [setup](../support/docs/00_04_setup.md), replace the quoted path with your study’s `02-bids/rawdata` folder.

```sh
.venv/bin/python 03-preprocessing/code/03_00_preprocess.py "/absolute/path/to/my ADNI study/02-bids/rawdata"
```

Find each pair’s outputs in `03-imaging/results/<PTID>/<pair>/fmriprep/` within your study.

<a id="input"></a>

## Input paths

### Raw BIDS input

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

### Paired session at `/data`

For each newly prepared pair, the runner builds `ses-EPIYYYYMMDDT1wYYYYMMDD` from the verified BOLD and T1w acquisition dates and mounts the pair read-only at `/data`.

| BOLD date | T1w date | Label from the two dates | Stage 03 |
|---|---|---|---|
| 2020-01-01 | 2020-01-01 | `ses-EPI20200101T1w20200101` | Mounted after verification |
| 2020-01-01 | 2020-01-02 | `ses-EPI20200101T1w20200102` | Held for cross-date review before folder creation |

```text
/data/                                             # verified same-day pair
├── dataset_description.json
└── sub-ADNI999S9999/ses-EPI20200101T1w20200101/
    ├── anat/
    │   ├── sub-ADNI999S9999_ses-EPI20200101T1w20200101_T1w.nii.gz
    │   └── sub-ADNI999S9999_ses-EPI20200101T1w20200101_T1w.json
    └── func/
        ├── sub-ADNI999S9999_ses-EPI20200101T1w20200101_task-rest_bold.nii.gz
        └── sub-ADNI999S9999_ses-EPI20200101T1w20200101_task-rest_bold.json
```

## Processing order

```mermaid
flowchart TD
    A["Check resources and verify the BOLD–T1w pair"] --> B{"Eligible for preprocessing?"}
    B -->|No| C["Record the reason"]
    B -->|Yes| D["MRIQC · measure image quality"]
    D --> E["T1w · extract brain, segment tissue and reconstruct surfaces"]
    D --> F["BOLD · estimate motion and correct slice timing when available"]
    E --> G["Estimate SyN distortion correction and BOLD-to-T1w alignment"]
    F --> G
    G --> H["Resample BOLD to output spaces"]
    H --> I["Verify and publish images, confounds and reports"]

    classDef input fill:#C9E5FF,stroke:#356B9A,color:#15334D,stroke-width:2px
    classDef process fill:#E6D8FA,stroke:#76549B,color:#39234D,stroke-width:2px
    classDef review fill:#FFE1A3,stroke:#8A6019,color:#472F08,stroke-width:2px
    classDef output fill:#ABE5CF,stroke:#2A745E,color:#123E32,stroke-width:2px
    classDef hold fill:#FFCDC4,stroke:#A24842,color:#542922,stroke-width:2px,stroke-dasharray:5 3
    class A input
    class E,F,G,H process
    class B,D review
    class I output
    class C hold
```

[fMRIPrep 25.2.7 methods](https://fmriprep.org/en/25.2.7/workflows.html) · [NiPreps source](https://github.com/nipreps/fmriprep/tree/25.2.7)

## Scripts and source

[Code](code/) · [Script table](docs/03_12_script_reference.md) · [Stage guides](docs/)

We kept 03.12 and 03.14–03.15 unchanged and adapted 03.07–03.11 and 03.13 from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
