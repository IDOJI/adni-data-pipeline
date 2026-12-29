# 🟥 Step 2 · Convert DICOM to NIfTI

## 🟩 Purpose

Convert the resting-state fMRI and T1w DICOM series selected in Step 1 to NIfTI images (`.nii.gz`) and JSON metadata (`.json`) in a separate folder for each participant.

## 🟩 Input

[DICOMs](../🔴01-selection/README.md#output) in `LONI_download/sourcedata/`, `01-selection/images/07.run-manifest.json` and [dcm2niix](../🔴00-installation/docs/00_01_software.md#dcm2niix).

Example of an extracted download with synthetic identifiers

![Finder view of the synthetic ADNI download for 999_S_0001, showing the scan folder, acquisition timestamp and four DICOM files under Image ID I801449.](../../.github/images/step-2-dicom-input.png)

```text
LONI_download/sourcedata/
└── ADNI_raw_dcm/
    └── 999_S_0001/                                      # Subject ID
        └── Axial_fcMRI__Eyes_Open_/                     # Scan name
            └── 2020-01-01_09_25_11.0/                   # Acquisition date and time
                └── I801449/                             # Image ID
                    └── ADNI_999_S_0001_MR_Axial_fcMRI__Eyes_Open___br_raw_20200102071914186_7051_S999901_I801449.dcm  # DICOM file
```

The acquisition folder gives the scan date (`2020-01-01`). The timestamp in the DICOM filename can differ.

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

Each scan in [`Step2_dcm to nifti/<PTID>/`](docs/02_00_convert_dicom.md#participant-folders) has a NIfTI image and a matching JSON file in `EPI/` or `T1/`. The JSON bytes remain unchanged from dcm2niix.

## 🟩 Next

[Step 3](../🔴03-bids/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
