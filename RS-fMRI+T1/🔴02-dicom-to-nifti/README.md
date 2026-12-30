# 🟥 Step 2 · Convert DICOM to NIfTI

## 🟩 Purpose

In this step, you'll turn the DICOM files for each scan you selected in Step 1 into a single NIfTI image (`.nii.gz`) and a JSON file (`.json`) that describes how the scan was taken.

## 🟩 Input

In your study folder, check that you have both of these from Step 1.

- [The downloaded scans](../🔴01-selection/README.md#output) in `LONI_download/sourcedata/`. Each scan can span several DICOM files (`.dcm`).
- `Step01_selection/images/07.run-manifest.json`, which tells the script which scans to convert.

The script uses [dcm2niix](../🔴00-installation/docs/step2_dcm2niix.md), the conversion tool you installed in Step 0.

Here's how to read the example under `ADNI_raw_dcm/` in the screenshot. The IDs are fictional.

- **Subject ID** · `999_S_0001` tells you whose scan this is.
- **Scan name** · `Axial_fcMRI__Eyes_Open_` identifies a resting-state fMRI scan with eyes open.
- **Acquisition date and time** · `2020-01-01_09_25_11.0` tells you when the scan was taken. If the filename shows a different date, use the folder date (`2020-01-01`).
- **Image ID** · `I801449` identifies this scan. You can follow it into the output folder below.
- **DICOM file** · All four filenames end in `_I801449.dcm`, so you can see that they belong to the same scan.

![Finder view of the synthetic ADNI download for 999_S_0001, showing the scan folder, acquisition timestamp and four DICOM files under Image ID I801449.](../../.github/images/step-2-dicom-input.png)

<a id="run"></a>

## 🟩 Run 💝

Replace the two example paths with your own, then run the whole block in your terminal.

- `REPO` is the full path to the `adni-data-pipeline/` folder from Step 0.
- `ADNI_WORK_DIR` is the full path to your private study folder, the one containing `Step01_selection/` and `LONI_download/`.
- `STEP_NAME` names the new folder inside your study folder. You can keep the name shown below.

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

Each participant gets a folder named after their Subject ID (`PTID`) in [`Step02_dicom-to-nifti/<PTID>/`](docs/02_00_convert_dicom.md#participant-folders). Look in `EPI/` for resting-state fMRI scans and in `T1/` for structural scans (T1w).

Look for `I801449` in `EPI/`. From the four DICOM files in the screenshot, you get one NIfTI image and a matching JSON file. Both filenames start with `999_S_0001_EPI_2020-01-01_I801449`. Step 2 keeps the JSON unchanged, exactly as dcm2niix wrote it.

### 🟨 Check your results

Open `sourcedata/conversion/conversion-audit.tsv` in the output folder. There's one row per selected Image ID. Check the `status` column.

- `converted` means the scan was saved successfully.
- `missing_dicom` means the script couldn't find the scan. Check that you downloaded and extracted the files for that Image ID.
- `held` means the script set the scan aside for review. Read the `reason` column to see what needs checking.

If any scan is `held` or `missing_dicom`, Step 2 returns a nonzero exit status, keeps successful outputs and creates `<STEP_NAME>_fail/failed_scans.xlsx` beside the output folder. Each row identifies an affected pair and its error. [Review the report and retry failed scans](docs/02_04_convert_dicom.md#review-failed-pairs-in-excel) in a fresh output folder.

Step 3 can continue with participants whose selected scans all converted. Keep the entire `sourcedata/conversion/` folder alongside the participant folders so Step 3 can verify the files. Copy the folder name you used for `STEP_NAME` into `PREVIOUS_STEP` in Step 3.

## 🟩 Next

[Step 3](../🔴03-bids/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
