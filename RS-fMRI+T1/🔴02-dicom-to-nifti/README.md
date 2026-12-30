# 🟥 Step 2 · Convert DICOM to NIfTI

## 🟩 Purpose

Convert the resting-state fMRI and T1w DICOM series selected in Step 1 to NIfTI images (`.nii.gz`) and JSON metadata (`.json`) in a separate folder for each participant.

## 🟩 Input

[DICOMs](../🔴01-selection/README.md#output) in `LONI_download/sourcedata/`, `Step01/images/07.run-manifest.json` and [dcm2niix](../🔴00-installation/docs/00_01_software.md#dcm2niix).

The example below shows a download with synthetic identifiers under `ADNI_raw_dcm/`.

- **Subject ID** · `999_S_0001`
- **Scan name** · `Axial_fcMRI__Eyes_Open_`
- **Acquisition date and time** · `2020-01-01_09_25_11.0`. Use the folder date (`2020-01-01`) because the timestamp in the DICOM filename can differ.
- **Image ID** · `I801449`
- **DICOM file** · Each of the four files ends in `_I801449.dcm`, matching the Image ID.

![Finder view of the synthetic ADNI download for 999_S_0001, showing the scan folder, acquisition timestamp and four DICOM files under Image ID I801449.](../../.github/images/step-2-dicom-input.png)

<a id="run"></a>

## 🟩 Run

Set `BASE_DIR` to the parent of `adni-data-pipeline/` and `adni-work/`. Change `STEP_NAME` to choose a new output folder inside the study.

```sh
# 1. Set the common parent directory
BASE_DIR="/path/to/parent"

# 2. Set the repository, study and output folder name
REPO="$BASE_DIR/adni-data-pipeline"
ADNI_WORK_DIR="$BASE_DIR/adni-work"
STEP_NAME="Step02"

# 3. Convert DICOM to NIfTI
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴02-dicom-to-nifti/code/02_00_convert_dicom.py" \
  "$ADNI_WORK_DIR" "$ADNI_WORK_DIR/$STEP_NAME"
```

<a id="output"></a>

## 🟩 Output

Each scan in [`Step02/<PTID>/`](docs/02_00_convert_dicom.md#participant-folders) has a NIfTI image and a matching JSON file in `EPI/` or `T1/`. The JSON bytes remain unchanged from dcm2niix. Check that every selected image is marked `converted` in `sourcedata/conversion/conversion-audit.tsv` inside the output folder. Use this folder’s name for `PREVIOUS_STEP` in Step 3.

## 🟩 Next

[Step 3](../🔴03-bids/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
