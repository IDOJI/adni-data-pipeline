# 🟥 Step 3 · Build BIDS

## 🟩 Purpose

Copy each EPI and T1w pair into a BIDS session and write new JSON sidecars from the unchanged Step 2 originals.

## 🟩 Input

[Step 2 Results](../🔴02-dicom-to-nifti/README.md#output)

### 🟨 Folder Tree

The example shows two synthetic participants in `Step02/`, the default output folder under `ADNI_WORK_DIR`. The first filename, `999_S_0001_EPI_2020-01-01_I801449.json`, shows how to read each part.

- **Subject ID** · `999_S_0001` identifies the participant ID of ADNI study and names the parent folder.
- **Scan type** · `EPI/` holds resting-state fMRI scans. `T1/` holds T1-weighted anatomical scans.
- **Acquisition date** · `2020-01-01` is the scan date in `YYYY-MM-DD` format.
- **Image ID** · `I801449` identifies the EPI scan. Its paired T1w scan has ID `I902451`.
- **File pair** · The `.nii.gz` file stores the image. Its `.json` sidecar stores the scan metadata. Both share the same base name.

![Step02 folders for synthetic participants 999_S_0001 and 999_S_0002. Each EPI and T1 folder contains a NIfTI image and a JSON file with the same base name.](../../.github/images/step-3-bids-input.png)

<a id="input-json"></a>

### 🟨 JSON

Each sidecar contains one JSON object. Its keys name the scan parameters and its values can be strings, numbers or arrays. This excerpt shows fields that `dcm2niix` can write for EPI scan `I801449`.

```json
{
  "Manufacturer": "Siemens",
  "MagneticFieldStrength": 3,
  "ImageType": ["ORIGINAL", "PRIMARY", "M"],
  "RepetitionTime": 2,
  "EchoTime": 0.03
}
```

- **Scanner** · `Manufacturer` names the vendor. `MagneticFieldStrength` gives the field strength in tesla.
- **Image type** · `ImageType` is an array of labels. Here `M` denotes a magnitude image.
- **Timing** · `RepetitionTime` is the interval between successive fMRI volumes. `EchoTime` is the delay from excitation to the echo. Both are in seconds.

Fields vary by scanner and sequence. Step 3 reads the subject ID, date and Image ID from the filename and adds them to the BIDS sidecar.

<a id="run"></a>

## 🟩 Run

Step 3 reads the NIfTI images and JSON files from the input folder you choose and writes the BIDS dataset beside it.

- **`REPO`** · The full path to `adni-data-pipeline/`.
- **`ADNI_WORK_DIR`** · The folder that contains your Step 2 results. For example, if your files are in `/path/to/adni-work/Step2/`, use `/path/to/adni-work`.
- **`STEP_NAME`** · The output folder name. Use `Step03` or choose another name. The folder must be new or empty.
- **`PREVIOUS_STEP`** · The folder name you used for `STEP_NAME` in Step 2. For the path above, set `PREVIOUS_STEP="Step2"`.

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

Step 3 checks the [files in the selected folder](docs/02_00_prepare_bids.md#choose-the-input) and records its path in the BIDS conversion record.

For a browser interface, open the [Step 3 GUI](../support/gui/README.md).

Each session records the study folder name as `BatchID`. To use a specific batch name, append `--batch-id Batch_001` to the command.

<a id="output"></a>

## 🟩 Output

### 🟨 Folder Tree

```text
study/
├── metadata/
│   └── current.json                 # Active dataset and conversion record
├── Step02/                          # Original inputs remain here
└── Step03/
    ├── dataset_description.json
    ├── README
    ├── sourcedata/
    │   ├── sub-999S0001.json        # First participant's session mapping
    │   ├── sub-999S0002.json        # Second participant's session mapping
    │   └── conversion/
    │       ├── conversion.json
    │       ├── conversion-hashes.csv
    │       └── …
    ├── sub-999S0001/
    │   └── ses-EPII801449T1I902451/
    │       ├── sub-999S0001_ses-EPII801449T1I902451_scans.tsv
    │       ├── func/
    │       │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_bold.json
    │       │   └── sub-999S0001_ses-EPII801449T1I902451_task-rest_bold.nii.gz
    │       └── anat/
    │           ├── sub-999S0001_ses-EPII801449T1I902451_T1w.json
    │           └── sub-999S0001_ses-EPII801449T1I902451_T1w.nii.gz
    └── sub-999S0002/
        └── ses-EPII803672T1I904673/
            ├── sub-999S0002_ses-EPII803672T1I904673_scans.tsv
            ├── func/
            │   ├── sub-999S0002_ses-EPII803672T1I904673_task-rest_bold.json
            │   └── sub-999S0002_ses-EPII803672T1I904673_task-rest_bold.nii.gz
            └── anat/
                ├── sub-999S0002_ses-EPII803672T1I904673_T1w.json
                └── sub-999S0002_ses-EPII803672T1I904673_T1w.nii.gz
```

Each `sourcedata/sub-<id>.json` records one participant's sessions, batch names, original and BIDS file stems and hashes. Step 4A reads the original JSON files from the Step 2 folder recorded in `sourcedata/conversion/conversion.json`.

### 🟨 JSON

The new `func/sub-999S0001_ses-EPII801449T1I902451_task-rest_bold.json` keeps the [Step 2 scan parameters](#input-json) and adds the five fields shown after `EchoTime`.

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

- **Scan identity** · `ADNISubjectID`, `ImageID` and `StudyDate` come from the Step 2 filename. Both sidecars store these values as strings.
- **BOLD** · `TaskName` identifies resting-state fMRI. `MatchedT1ImageID` identifies the paired T1w scan.
- **T1w** · The matching `anat/…_T1w.json` has its own `ImageID` of `"902451"` and records `MatchedFMRIImageID` as `"801449"`.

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
