# Download and inventory DICOMs

## Prepare downloads

1. Sign in to [LONI IDA](https://ida.loni.usc.edu/login.jsp) with [approved access](../../🔴01-selection/docs/01_01_request_adni_access.md).
2. Download the Image IDs in `Step01_selection/2.selected-data/09.download-candidates.txt`. Keep [QC review candidates](../../🔴01-selection/docs/01_02_check_source_quality.md#inspect-missing-grades) separate.
3. Extract each batch under [`Step01_selection/3.downloaded-dcm/`](../../🔴01-selection/README.md#output). Preserve filenames and the folders for each participant, series, date and Image ID. Match any earlier downloads by Image ID.

## Inventory a batch

Conversion finds the series automatically. For a separate inventory, specify the folder immediately above the participants. The path must be writable and contain no spaces. **This script replaces the previous inventory there.**

```sh
bash "$REPO/RS-fMRI+T1/🔴03-bids/code/optional/02_01_create_dicom_dir_csv.sh" \
  --path2dicom "$ADNI_WORK_DIR/Step01_selection/3.downloaded-dcm/batch-a/ADNI"
```

Compare each row of `unzipped_dicom_dirs_inventory.csv` with the participant, description, date and Image ID in the IDA collection. Repeat for each batch.

[ADNI FAQ](https://adni.loni.usc.edu/help-faqs/faqs/) · [Arani et al.](https://doi.org/10.1002/alz.14162) · [Stage evidence](../../support/docs/00_09_stage_evidence.md#stage-2)
