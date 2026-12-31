# 🟥 Step 3 · Build BIDS

## 🟩 Purpose

Copy each BOLD–T1w pair into a BIDS session and add study details to the new JSON files.

## 🟩 Input

[Step 2 Results](../🔴02-dicom-to-nifti/README.md#output)

Keep the participant folders with their `subject.json`, NIfTI images and matching JSON files. Step 3 reads the recorded pairs from Step 2 and checks each BIDS copy before saving the dataset. The original clinical CSV files and DICOM downloads can be offline.

### 🟨 Folder Tree

[Input folders, scan filenames and BOLD–T1w pairing](docs/02_04_bids_input.md)

![Step02_dicom-to-nifti/ folders for synthetic participants 999_S_0001 and 999_S_0002. Each EPI and T1 folder contains a NIfTI image and a JSON file with the same base name.](../../.github/images/step-3-bids-input.png)

<a id="input-json"></a>

### 🟨 JSON

The example below shows five fields from the Step 2 JSON file for BOLD scan `I801449` in the Step 2 `EPI/` folder.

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

[File names, JSON fields, participant mappings and missing scans](docs/02_03_bids_output.md)

### 🟨 Folder Tree

`Step03_BIDS/` contains one folder per participant. The checksummed `subject.json` records that participant’s files, available Step 1 evidence and the complete root dataset description. Each `_mapping.json` links the original scans to their BIDS sessions. Step 3 copies the BOLD image from `EPI/` to `func/` as `*_bold.nii.gz` and the T1w image from `T1/` to `anat/` as `*_T1w.nii.gz`.

```text
$ADNI_WORK_DIR/
├── Step02_dicom-to-nifti/                          # Original inputs remain here
├── Step03_BIDS_❌fail/                            # Only for unmatched BOLD scans
│   └── failed_scans.xlsx
└── Step03_BIDS/
    ├── .bidsignore                     # Excludes pipeline records from BIDS validation
    ├── dataset_description.json        # Records the dataset name, BIDS version and generator
    ├── sub-999S0001/
    │   ├── subject.json
    │   ├── sub-999S0001_mapping.json
    │   └── ses-EPII801449T1I902451/
    │       ├── func/
    │       │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_bold.json
    │       │   └── sub-999S0001_ses-EPII801449T1I902451_task-rest_bold.nii.gz
    │       └── anat/
    │           ├── sub-999S0001_ses-EPII801449T1I902451_T1w.json
    │           └── sub-999S0001_ses-EPII801449T1I902451_T1w.nii.gz
    └── sub-999S0002/
        ├── subject.json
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

The T1w sidecar uses `MatchedFMRIImageID` to identify the paired BOLD scan.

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

## 🟩 Next

[Step 4A](../🔴04-preprocessing-fMRIPrep/a-preparation/README.md) (optional metadata recovery) · [Step 4B](../🔴04-preprocessing-fMRIPrep/b-preprocessing/README.md) (direct preprocessing)

# 🟥 References

[Guides](docs/) · [Code](code/)
