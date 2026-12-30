# 🟥 Step 3 · Build BIDS

## 🟩 Purpose

Copy each EPI–T1w pair into a BIDS session and add study details to the new JSON files.

## 🟩 Input

[Step 2 Results](../🔴02-dicom-to-nifti/README.md#output)

### 🟨 Folder Tree

The [Run command](#run) requires the input folder `$ADNI_WORK_DIR/$PREVIOUS_STEP/` to follow the structure shown below. Place each participant’s folder directly inside it. Each participant folder must contain `EPI/` and `T1/` subfolders with matching `.nii.gz` and `.json` files.

The screenshot shows the folders for two synthetic participants in `$ADNI_WORK_DIR/Step02/`. The first filename is `999_S_0001_EPI_2020-01-01_I801449.json`.

- **Subject ID** · `999_S_0001` is the participant’s ADNI ID and the name of their folder.
- **Scan type** · `EPI` denotes resting-state fMRI. The `EPI/` folder holds these scans and `T1/` holds T1-weighted anatomical scans.
- **Acquisition date** · The scan took place on `2020-01-01` (`YYYY-MM-DD`).
- **Image ID** · `I801449` identifies the EPI scan and `I902451` identifies its paired T1w scan.
- **File pair** · The NIfTI image (`.nii.gz`) and its metadata file (`.json`), called a sidecar, share the same filename stem.

![Step02 folders for synthetic participants 999_S_0001 and 999_S_0002. Each EPI and T1 folder contains a NIfTI image and a JSON file with the same base name.](../../.github/images/step-3-bids-input.png)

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

Each key names a scan parameter. Its value can be a string, a number or an array.

- **Scanner** · `Manufacturer` gives the scanner brand. `MagneticFieldStrength` gives the field strength in tesla.
- **Image type** · `ImageType` lists the image labels. Here, `M` means the scan is a magnitude image.
- **Timing** · `RepetitionTime` is the time between successive fMRI volumes. `EchoTime` is the time from excitation to the echo. Both values are in seconds.

The fields that `dcm2niix` writes vary by scanner and imaging sequence.

<a id="run"></a>

## 🟩 Run

Set the four variables below. In this example, Step 3 reads `Step02/` and writes the BIDS dataset to `Step03/`. Both folders are under `ADNI_WORK_DIR`.

- **`REPO`** · The full path to `adni-data-pipeline/`.
- **`ADNI_WORK_DIR`** · The full path to the parent of `Step02/`. For `/path/to/adni-work/Step02/`, use `/path/to/adni-work`.
- **`STEP_NAME`** · The name of a new or empty folder for the BIDS dataset.
- **`PREVIOUS_STEP`** · The value of `STEP_NAME` from Step 2. If you used a different folder name, replace `Step02` with that name.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step03"
PREVIOUS_STEP="Step02"

"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴03-bids/code/02_00_prepare_bids.py" \
  "$ADNI_WORK_DIR" "$ADNI_WORK_DIR/$PREVIOUS_STEP" \
  --bids "$ADNI_WORK_DIR/$STEP_NAME"
```

<a id="output"></a>

## 🟩 Output

### 🟨 Folder Tree

```text
$ADNI_WORK_DIR/
├── Step02/                          # Original inputs remain here
└── Step03/
    ├── .bidsignore                     # Excludes pipeline records from BIDS validation
    ├── dataset_description.json        # Records the dataset name, BIDS version and generator
    ├── adni_verification.json          # When verified selection and QC records are available
    ├── README                          # Summarizes the dataset and points to participant mappings
    ├── sub-999S0001/
    │   ├── sub-999S0001_mapping.json
    │   └── ses-EPII801449T1I902451/
    │       ├── sub-999S0001_ses-EPII801449T1I902451_scans.tsv
    │       ├── func/
    │       │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_bold.json
    │       │   └── sub-999S0001_ses-EPII801449T1I902451_task-rest_bold.nii.gz
    │       └── anat/
    │           ├── sub-999S0001_ses-EPII801449T1I902451_T1w.json
    │           └── sub-999S0001_ses-EPII801449T1I902451_T1w.nii.gz
    └── sub-999S0002/
        ├── sub-999S0002_mapping.json
        └── ses-EPII803672T1I904673/
            ├── sub-999S0002_ses-EPII803672T1I904673_scans.tsv
            ├── func/
            │   ├── sub-999S0002_ses-EPII803672T1I904673_task-rest_bold.json
            │   └── sub-999S0002_ses-EPII803672T1I904673_task-rest_bold.nii.gz
            └── anat/
                ├── sub-999S0002_ses-EPII803672T1I904673_T1w.json
                └── sub-999S0002_ses-EPII803672T1I904673_T1w.nii.gz
```

Each `sub-<id>_mapping.json` lists that participant’s sessions, batch names, original and BIDS file paths, and hashes. `.bidsignore` excludes these mappings from BIDS validation.

**Verification records**

Keep the complete Step 3 folder together. `adni_verification.json` stores the participant mapping hashes, pair decisions, scan ages and QC evidence used from Step 4A onward. `dataset_description.json` records its SHA-256 hash. The original paths below document where the scans came from.

Current Step 2 conversions carry the verified records. For earlier conversions and standalone NIfTI files, Step 3 can read the recorded selection or the study’s selection folder. Without verified records, Step 3 can organize images but Step 4A cannot approve them. Rebuild Step 3 in a fresh folder with the records available.

### 🟨 JSON

In `func/sub-999S0001_ses-EPII801449T1I902451_task-rest_bold.json`, the first five fields come from the [Step 2 JSON file](#input-json). Step 3 adds the last five.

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

- **Both scans** · Step 3 reads `ADNISubjectID`, `ImageID` and `StudyDate` from each Step 2 filename and stores them as strings.
- **BOLD** · `TaskName` is `"rest"` for resting-state fMRI. `MatchedT1ImageID` gives the ID of the paired T1w scan.
- **T1w** · In `anat/…_T1w.json`, `ImageID` is `"902451"` and `MatchedFMRIImageID` points back to the BOLD scan `"801449"`.

### 🟨 Naming rules

| Field | Step 2 | BIDS name or location |
|---|---|---|
| Subject ID | `999_S_0001` | `sub-999S0001` |
| Session | EPI `I801449` + T1w `I902451` | `ses-EPII801449T1I902451` |
| Resting-state fMRI | `EPI/` | `func/…_task-rest_bold` |
| T1-weighted MRI | `T1/` | `anat/…_T1w` |
| Scan date | `2020-01-01` | Recorded as `StudyDate` in each sidecar |

## 🟩 Next

[Step 4A](../🔴04-preprocessing-fMRIPrep/a-preparation/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
