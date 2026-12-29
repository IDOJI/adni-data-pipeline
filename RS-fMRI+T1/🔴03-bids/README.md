# 🟥 Step 3 · Build BIDS

## 🟩 Purpose

Copy each EPI and T1w pair into an independent BIDS session while preserving the Step 2 inputs and original JSON bytes.

## 🟩 Input

[Step 2 Results](../🔴02-dicom-to-nifti/README.md#output)

```text
Step02/
├── 999_S_0001/
│   ├── EPI/
│   │   ├── 999_S_0001_EPI_2020-01-01_I801449.json
│   │   └── 999_S_0001_EPI_2020-01-01_I801449.nii.gz
│   └── T1/
│       ├── 999_S_0001_T1_2020-01-01_I902.json
│       └── 999_S_0001_T1_2020-01-01_I902.nii.gz
└── 999_S_0002/
    ├── EPI/
    │   ├── 999_S_0002_EPI_2020-02-02_I803.json
    │   └── 999_S_0002_EPI_2020-02-02_I803.nii.gz
    └── T1/
        ├── 999_S_0002_T1_2020-02-02_I904.json
        └── 999_S_0002_T1_2020-02-02_I904.nii.gz
```

<a id="run"></a>

## 🟩 Run

Use the same `BASE_DIR` as Step 2. Step 3 reads the input folder recorded in `metadata/nifti.json`. Set `STEP_NAME` to a new or empty folder inside the study.

```sh
# 1. Set the common parent directory
BASE_DIR="/path/to/parent"

# 2. Set the repository, study and output folder name
REPO="$BASE_DIR/adni-data-pipeline"
ADNI_WORK_DIR="$BASE_DIR/adni-work"
STEP_NAME="Step03"

# 3. Build the BIDS dataset
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴03-bids/code/02_00_prepare_bids.py" \
  "$ADNI_WORK_DIR" --bids "$ADNI_WORK_DIR/$STEP_NAME"
```

Each session records the study folder name as `BatchID`. To use a specific batch name, append `--batch-id Batch_001` to the command.

<a id="output"></a>

## 🟩 Output

```text
study/
├── metadata/
│   ├── nifti.json                   # When Step 2 ran in this study
│   └── current.json                 # Active dataset and conversion record
├── Step02/                          # Original inputs remain here
└── Step03/
    ├── dataset_description.json
    ├── sourcedata/
    │   ├── sub-999S0001.json        # First participant's session mapping
    │   ├── sub-999S0002.json        # Second participant's session mapping
    │   └── conversion/original-json/
    │       ├── I801449.json
    │       ├── I902.json
    │       ├── I803.json
    │       └── I904.json
    ├── sub-999S0001/
    │   └── ses-EPII801449T1I902/
    │       ├── sub-999S0001_ses-EPII801449T1I902_scans.tsv
    │       ├── func/
    │       │   ├── sub-999S0001_ses-EPII801449T1I902_task-rest_bold.json
    │       │   └── sub-999S0001_ses-EPII801449T1I902_task-rest_bold.nii.gz
    │       └── anat/
    │           ├── sub-999S0001_ses-EPII801449T1I902_T1w.json
    │           └── sub-999S0001_ses-EPII801449T1I902_T1w.nii.gz
    └── sub-999S0002/
        └── ses-EPII803T1I904/
            ├── sub-999S0002_ses-EPII803T1I904_scans.tsv
            ├── func/
            │   ├── sub-999S0002_ses-EPII803T1I904_task-rest_bold.json
            │   └── sub-999S0002_ses-EPII803T1I904_task-rest_bold.nii.gz
            └── anat/
                ├── sub-999S0002_ses-EPII803T1I904_T1w.json
                └── sub-999S0002_ses-EPII803T1I904_T1w.nii.gz
```

### 🟨 Naming rules

| Field | Step 2 | BIDS name or location |
|---|---|---|
| Subject ID | `999_S_0001` | `sub-999S0001` |
| Session | EPI `I801449` + T1w `I902` | `ses-EPII801449T1I902` |
| Resting-state fMRI | `EPI/` | `func/…_task-rest_bold` |
| T1-weighted MRI | `T1/` | `anat/…_T1w` |
| Scan date | `2020-01-01` | Recorded as `StudyDate` in each sidecar |

Each `sourcedata/sub-<id>.json` records the participant's sessions, batch names, original and BIDS file stems and hashes. Both BIDS sidecars include `ADNISubjectID`, `ImageID` and `StudyDate`. The resting BOLD sidecar also records `TaskName` as `rest` and `MatchedT1ImageID` as `902` in the first session. The corresponding T1w sidecar records `MatchedFMRIImageID` as `801449`.

## 🟩 Next

[Step 4A](../🔴04-preprocessing-fMRIPrep/a-preparation/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
