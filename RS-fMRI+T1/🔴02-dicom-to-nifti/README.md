# 🟥 Step 2 · Convert DICOM to NIfTI

## 🟩 Purpose

Convert the resting-state fMRI and T1w DICOM series selected in Step 1 to NIfTI images (`.nii.gz`) and JSON metadata (`.json`) in a separate folder for each participant.

## 🟩 Input

[DICOMs](../🔴01-selection/README.md#output) in `LONI_download/sourcedata/`, `01-selection/images/07.run-manifest.json` and [dcm2niix](../🔴00-installation/docs/00_01_software.md#dcm2niix).

<a id="run"></a>

## 🟩 Run

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴02-dicom-to-nifti/code/02_00_convert_dicom.py" "$ADNI_WORK_DIR"
```

<a id="output"></a>

## 🟩 Output

Under [`nifti_from_dicom/<PTID>/`](docs/02_00_convert_dicom.md#participant-folders), check that each selected scan in `EPI/` and `T1/` has a matching JSON file. If counts differ, [check the conversion audit](docs/02_04_convert_dicom.md#review-source-and-conversion-evidence).

## 🟩 Next

[Step 3](../🔴03-bids/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
