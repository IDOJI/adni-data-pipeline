# 🟥 Step 2 · Convert DICOM to NIfTI

## 🟩 Purpose

Convert the DICOM files for each BOLD EPI or T1w scan selected in Step 1 into one NIfTI image (`.nii.gz`) and a JSON file (`.json`) with acquisition details.

## 🟩 Input

In your study folder, check that you have both of these from Step 1.

- [The downloaded scans](../🔴01-selection/README.md#output) in `Step01_selection/3.downloaded-dcm/`. Each scan can span several DICOM files (`.dcm`).
- The selection in `Step01_selection/2.selected-data/`. Keep `07.run-manifest.json` with `00.candidate-images.csv`, `09.download-candidates.txt`, `bids_session_mapping.tsv` and the participant folders.

Step 1 checks the original CSV files. Step 2 can run without `1.clinical-data/`. It [checks the downloaded DICOMs and the resulting NIfTI files](docs/02_04_convert_dicom.md#review-source-and-conversion-evidence) for the selected Image IDs.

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
- `ADNI_WORK_DIR` is the full path to your private study folder, the one containing `Step01_selection/`.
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

`EPI/` contains resting-state BOLD fMRI images acquired using echo-planar imaging (EPI). `T1/` contains T1-weighted structural images (T1w).

This example uses `STEP_NAME="Step02"`. Step 2 creates a failure folder beside `Step02/` only when a scan is `held` or `missing_dicom`.

```text
$ADNI_WORK_DIR/
├── Step02/
│   ├── 999_S_0001/
│   │   ├── 999_S_0001_conversion.json
│   │   ├── EPI/
│   │   │   ├── 999_S_0001_EPI_2020-01-01_I801449.nii.gz
│   │   │   └── 999_S_0001_EPI_2020-01-01_I801449.json
│   │   └── T1/
│   │       ├── 999_S_0001_T1_2020-01-01_I902451.nii.gz
│   │       └── 999_S_0001_T1_2020-01-01_I902451.json
│   └── conversion-audit.tsv
└── Step02_❌fail/
    └── failed_scans.xlsx
```

With the default name in the Run block, each [participant folder](docs/02_00_convert_dicom.md#participant-folders) is under `Step02_dicom-to-nifti/<PTID>/`. Replace `<PTID>` with the Subject ID.

For each converted Image ID, `<PTID>_conversion.json` records the DICOM instance count, frame layout and NIfTI dimensions under `conversion_checks`.

Look for `I801449` in `EPI/`. From the four DICOM files in the screenshot, you get one NIfTI image and a matching JSON file. Both filenames start with `999_S_0001_EPI_2020-01-01_I801449`. Step 2 keeps the JSON unchanged, exactly as dcm2niix wrote it.

### 🟨 Check your results

Each participant’s `<PTID>_conversion.json` records the conversion status and hashes for their own scans. Open `conversion-audit.tsv` in the output folder. There's one row per selected Image ID. Check the `status` column.

- `converted` means the scan was saved successfully.
- `missing_dicom` means the script couldn't find the scan. Check that you downloaded and extracted the files for that Image ID.
- `held` means the script set the scan aside for review. Read the `reason` column to see what needs checking.

### 🟨 Example of `failed_scans.xlsx`

If a scan fails, Step 2 keeps the successful conversions and prints the path to the report. It adds `_❌fail` to the folder name you chose for `STEP_NAME`.

- With `STEP_NAME="Step02"` as shown above, open `Step02_❌fail/failed_scans.xlsx`.
- With the default name in the Run block, open `Step02_dicom-to-nifti_❌fail/failed_scans.xlsx`.

Open the **Errors** sheet. Each row identifies a BOLD–T1w pair by its `EPI Image ID` and `T1 Image ID`. The first word in **Error Message** tells you which scan to check. These examples use fictional IDs.

| Subject ID | EPI Image ID | T1 Image ID | Error Message |
|---|---|---|---|
| 999_S_0003 | I801450 | I902452 | T1 (missing_dicom) — Selected Image ID was not found in the download |
| 999_S_0004 | I801451 | I902453 | EPI (held) — Multiple source folders for the same Image ID |

For the first row, check whether you downloaded and extracted `I902452`. For the second, look for duplicate folders containing `I801451`.

### 🟨 Continue to Step 3

You can continue to Step 3 with **participants whose selected scans all show `converted`**. For example, if one participant is missing a T1w scan, Step 3 sets aside all scans for that participant and continues with the others.

Keep the audit with the participant folders. For older runs, keep the entire `sourcedata/conversion/` folder. In Step 3, set `PREVIOUS_STEP` to the folder name you used for `STEP_NAME` here. You can [retry failed scans](docs/02_04_convert_dicom.md#review-source-and-conversion-evidence) later.

## 🟩 Next

[Step 3](../🔴03-bids/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
