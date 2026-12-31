# 🟥 Step 3 · Input folder tree

## 🟩 Step 2 files

For the [Run command](../README.md#run), point `$ADNI_WORK_DIR/$PREVIOUS_STEP/` to the Step 2 folder. Keep the conversion audit if available. Each scan needs a matching `.nii.gz` and `.json` in the participant’s `EPI/` or `T1/` folder.

## 🟩 Reading a scan filename

The [folder tree](../README.md#input) shows the folders for two synthetic participants in `$ADNI_WORK_DIR/Step02_dicom-to-nifti/`. The first filename is `999_S_0001_EPI_2020-01-01_I801449.json`.

- The **subject ID** `999_S_0001` also names the participant’s folder.
- The **scan type** is `EPI` for resting-state BOLD fMRI and `T1` for a T1-weighted anatomical scan.
- The **acquisition date** is `2020-01-01` in `YYYY-MM-DD` format.
- The **Image ID** `I801449` identifies the BOLD scan. Its paired T1w scan has ID `I902451`.
- Each **file pair** shares a filename stem. The `.nii.gz` file contains the image and the `.json` sidecar contains its metadata.

## 🟩 BOLD–T1w pairing

Step 3 keeps verified pairs from the selection records. **Without a verified mapping**, it matches each BOLD scan to the same participant’s closest T1w within **28 days before or after** the BOLD acquisition date, including day 28. A T1w can serve multiple BOLD scans. If no T1w qualifies or the closest scans tie, Step 3 warns you and skips that BOLD scan. [Pairing rules and options](02_00_prepare_bids.md#pair-scans-by-filename)
