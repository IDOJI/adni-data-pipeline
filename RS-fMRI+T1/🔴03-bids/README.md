# 🟥 Step 3 · Build BIDS

## 🟩 Purpose

Copy each EPI–T1w pair into a BIDS session and add study details to the new JSON files.

## 🟩 Input

[Step 2 Results](../🔴02-dicom-to-nifti/README.md#output)

### 🟨 Folder Tree

The [Run command](#run) requires the input folder `$ADNI_WORK_DIR/$PREVIOUS_STEP/` to follow the structure shown below. Place each participant’s folder directly inside it. Each participant folder must contain `EPI/` and `T1/` subfolders with matching `.nii.gz` and `.json` files.

The screenshot shows the folders for two synthetic participants in `$ADNI_WORK_DIR/Step02_dicom-to-nifti/`. The first filename is `999_S_0001_EPI_2020-01-01_I801449.json`.

- The **subject ID** `999_S_0001` also names the participant’s folder.
- The **scan type** is `EPI` for resting-state fMRI and `T1` for a T1-weighted anatomical scan.
- The **acquisition date** is `2020-01-01` in `YYYY-MM-DD` format.
- The **Image ID** `I801449` identifies the EPI scan. Its paired T1w scan has ID `I902451`.
- Each **file pair** shares a filename stem. The `.nii.gz` file contains the image and the `.json` sidecar contains its metadata.

![Step 2 folders for synthetic participants 999_S_0001 and 999_S_0002. Each EPI and T1 folder contains a NIfTI image and a JSON file with the same base name.](../../.github/images/step-3-bids-input.png)

<a id="input-json"></a>

### 🟨 JSON

The example below shows five fields from the Step 2 JSON file for EPI scan `I801449`.

```json
{
  "Manufacturer": "Siemens",
  "MagneticFieldStrength": 3,
  "ImageType": ["ORIGINAL", "PRIMARY", "M"],
  "RepetitionTime": 2,
  "EchoTime": 0.03
}
```

- `Manufacturer` is the scanner brand.
- `MagneticFieldStrength` is the field strength in tesla.
- `ImageType` is an array of image labels. Here, `M` means magnitude.
- `RepetitionTime` is the interval between successive fMRI volumes in seconds.
- `EchoTime` is the time from excitation to the echo in seconds.

<a id="run"></a>

## 🟩 Run 💝

- `REPO` — The full path to the `adni-data-pipeline/` repository from Step 0.
- `ADNI_WORK_DIR` — The full path to the parent of the Step 2 output folder. For `/path/to/adni-work/Step02_dicom-to-nifti/`, use `/path/to/adni-work`.
- `STEP_NAME` — The name of a new or empty folder for the BIDS dataset. The default is `Step03_BIDS`.
- `PREVIOUS_STEP` — The folder name you used for `STEP_NAME` in Step 2, usually `Step02_dicom-to-nifti`.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step03_BIDS"
PREVIOUS_STEP="Step02_dicom-to-nifti"

"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴03-bids/code/02_00_prepare_bids.py" \
  "$ADNI_WORK_DIR" "$ADNI_WORK_DIR/$PREVIOUS_STEP" \
  --bids "$ADNI_WORK_DIR/$STEP_NAME"
```

<a id="output"></a>

## 🟩 Output

### 🟨 Folder Tree

`Step03_BIDS/` contains one folder per participant. Each `_mapping.json` links the original scans to their BIDS sessions. Each session holds a BOLD scan in `func/` and a T1w scan in `anat/`.

```text
$ADNI_WORK_DIR/
├── Step02_dicom-to-nifti/                          # Original inputs remain here
└── Step03_BIDS/
    ├── .bidsignore                     # Excludes pipeline records from BIDS validation
    ├── dataset_description.json        # Records the dataset name, BIDS version and generator
    ├── sub-999S0001/
    │   ├── sub-999S0001_mapping.json
    │   └── ses-EPII801449T1I902451/
    │       ├── func/
    │       │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_bold.json
    │       │   └── sub-999S0001_ses-EPII801449T1I902451_task-rest_bold.nii.gz
    │       └── anat/
    │           ├── sub-999S0001_ses-EPII801449T1I902451_T1w.json
    │           └── sub-999S0001_ses-EPII801449T1I902451_T1w.nii.gz
    └── sub-999S0002/
        ├── sub-999S0002_mapping.json
        └── ses-EPII803672T1I904673/
            ├── func/
            │   ├── sub-999S0002_ses-EPII803672T1I904673_task-rest_bold.json
            │   └── sub-999S0002_ses-EPII803672T1I904673_task-rest_bold.nii.gz
            └── anat/
                ├── sub-999S0002_ses-EPII803672T1I904673_T1w.json
                └── sub-999S0002_ses-EPII803672T1I904673_T1w.nii.gz
```

### 🟨 JSON

The BOLD sidecar combines [Step 2 acquisition metadata](#input-json) with the participant ID, scan ID, date, task and paired T1w ID.

```json
{
  "Manufacturer": "Siemens",
  "MagneticFieldStrength": 3,
  "ImageType": ["ORIGINAL", "PRIMARY", "M"],
  "RepetitionTime": 2,
  "EchoTime": 0.03,
  "ADNISubjectID": "999_S_0001",
  "ImageID": "801449",
  "StudyDate": "2020-01-01",
  "TaskName": "rest",
  "MatchedT1ImageID": "902451"
}
```

The T1w sidecar uses `MatchedFMRIImageID` to identify the paired BOLD scan.

### 🟨 Naming rules

[File names, JSON fields, participant mappings and missing scans](docs/02_03_bids_output.md)

## 🟩 Next

[Step 4A](../🔴04-preprocessing-fMRIPrep/a-preparation/README.md) (optional metadata recovery) · [Step 4B](../🔴04-preprocessing-fMRIPrep/b-preprocessing/README.md) (direct preprocessing)

# 🟥 References

[Guides](docs/) · [Code](code/)
