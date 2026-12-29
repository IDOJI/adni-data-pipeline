# 🟥 Step 3 · Build BIDS

## 🟩 Purpose

Organize the selected BOLD and T1w images and their sidecars into one BIDS session per pair.

## 🟩 Input

[Step 2 Results](../🔴02-dicom-to-nifti/README.md#output)

```text
nifti_from_dicom/
├── 999_S_0001/
│   ├── EPI/
│   │   ├── 999_S_0001_EPI_2020-01-01_I801.json
│   │   └── 999_S_0001_EPI_2020-01-01_I801.nii.gz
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

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR"
```

<a id="output"></a>

## 🟩 Output

```text
$ADNI_WORK_DIR/
├── metadata/
│   └── bids_path_mapping.json
└── bids/
    ├── dataset_description.json
    ├── participants.tsv
    ├── task-rest_bold.json             # Optional shared task metadata
    ├── sub-999S0001/
    │   └── ses-EPII801T1I902/
    │       ├── func/
    │       │   ├── sub-999S0001_ses-EPII801T1I902_task-rest_bold.json
    │       │   └── sub-999S0001_ses-EPII801T1I902_task-rest_bold.nii.gz
    │       └── anat/
    │           ├── sub-999S0001_ses-EPII801T1I902_T1w.json
    │           └── sub-999S0001_ses-EPII801T1I902_T1w.nii.gz
    └── sub-999S0002/
        └── ses-EPII803T1I904/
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
| Session | EPI `I801` + T1w `I902` | `ses-EPII801T1I902` |
| Resting-state fMRI | `EPI/` | `func/…_task-rest_bold` |
| T1-weighted MRI | `T1/` | `anat/…_T1w` |
| Scan date | `2020-01-01` | Recorded in `conversion-audit.tsv` |

The proposed `bids_path_mapping.json` would link each BIDS path to its original path so you could restore the original file and folder names.

## 🟩 Next

[Step 4A](../🔴04-preprocessing-fMRIPrep/a-preparation/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
