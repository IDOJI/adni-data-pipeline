# 🟥 Step 2 · Convert DICOM to NIfTI

## 🟩 Purpose

Convert the resting-state fMRI and T1w DICOM series selected in Step 1 to NIfTI images (`.nii.gz`) and JSON metadata (`.json`) in a separate folder for each participant.

## 🟩 Input

[DICOMs](../🔴01-selection/README.md#output) in `LONI_download/sourcedata/`, `Step01_selection/images/07.run-manifest.json` and [dcm2niix](../🔴00-installation/docs/step2_dcm2niix.md).

The example below shows a download with synthetic identifiers under `ADNI_raw_dcm/`.

- **Subject ID** · `999_S_0001`
- **Scan name** · `Axial_fcMRI__Eyes_Open_`
- **Acquisition date and time** · `2020-01-01_09_25_11.0`. Use the folder date (`2020-01-01`) because the timestamp in the DICOM filename can differ.
- **Image ID** · `I801449`
- **DICOM file** · Each of the four files ends in `_I801449.dcm`, matching the Image ID.

![Finder view of the synthetic ADNI download for 999_S_0001, showing the scan folder, acquisition timestamp and four DICOM files under Image ID I801449.](../../.github/images/step-2-dicom-input.png)

<a id="run"></a>

## 🟩 Run

- `REPO` — The full path to the `adni-data-pipeline/` repository from Step 0.
- `ADNI_WORK_DIR` — The full path to the private study folder from Step 0. Step 2 reads the Step 1 selection and the DICOMs in `LONI_download/sourcedata/`.
- `STEP_NAME` — The folder name for the converted NIfTI images and JSON files. The default is `Step02_dicom-to-nifti`.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step02_dicom-to-nifti"

"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴02-dicom-to-nifti/code/02_00_convert_dicom.py" \
  "$ADNI_WORK_DIR" "$ADNI_WORK_DIR/$STEP_NAME"
```

<a id="output"></a>

## 🟩 Output

### 🟨 Folder Tree

```text
$ADNI_WORK_DIR/
└── Step02_dicom-to-nifti/
    ├── 999_S_0001/
    │   ├── EPI/
    │   │   ├── 999_S_0001_EPI_2020-01-01_I801449.nii.gz
    │   │   └── 999_S_0001_EPI_2020-01-01_I801449.json
    │   └── T1/
    │       ├── 999_S_0001_T1_2020-01-01_I902451.nii.gz
    │       └── 999_S_0001_T1_2020-01-01_I902451.json
    └── sourcedata/
        └── conversion/
            └── conversion-audit.tsv
```

In [`Step02_dicom-to-nifti/<PTID>/`](docs/02_00_convert_dicom.md#participant-folders), each scan has a NIfTI image and a matching JSON file in `EPI/` or `T1/`. The JSON bytes remain unchanged from dcm2niix. When source QC is available, Step 2 saves the selected pairs and QC evidence in `pair-records.json` so Step 3 can run with Step 1 offline. The conversion folder also contains [other evidence files](docs/02_04_convert_dicom.md#inspect-conversion-records).

Check that every selected image is marked `converted` in `conversion-audit.tsv`. Keep `sourcedata/conversion/` with the images, and use the output folder’s name for `PREVIOUS_STEP` in Step 3.

## 🟩 Next

[Step 3](../🔴03-bids/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
