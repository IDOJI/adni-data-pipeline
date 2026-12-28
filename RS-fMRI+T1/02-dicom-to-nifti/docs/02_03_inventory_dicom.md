# Step 2 · Optional DICOM inventory

## List one extracted batch

Step 2 finds selected Image IDs automatically. To inspect the folder names separately, point the inventory script to the directory immediately above the participant folders. Use a writable path without spaces. The script replaces the previous inventory there.

```sh
bash "$REPO/RS-fMRI+T1/03-bids/code/02_01_create_dicom_dir_csv.sh" \
  --path2dicom "$ADNI_WORK_DIR/LONI_download/sourcedata/batch-a/ADNI"
```

## Check the inventory

Compare the subject, description, acquisition date and Image ID in `unzipped_dicom_dirs_inventory.csv` with the IDA collections. Repeat for each batch before [conversion](02_04_convert_dicom.md).
