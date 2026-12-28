# Step 2 · Convert selected DICOM series to NIfTI

[Run Step 2](../README.md#run) · [All Step 2 guides](README.md)

Step 2 converts each selected Image ID once. It writes one compressed NIfTI image and one JSON metadata file per acquisition.

## Prepare the inputs

1. Keep the [Step 1 selection](../../01-selection/README.md) and its receipt at `$ADNI_WORK_DIR/01-selection/images/07.run-manifest.json`. Use `--selection PATH` if the receipt is elsewhere.
2. [Download the selected series](02_02_download_images.md) and preserve the [participant, date and Image ID folders](../README.md#download-folders) under `$ADNI_WORK_DIR/LONI_download/sourcedata/`. The converter searches subfolders automatically. The [separate inventory](02_03_inventory_dicom.md) is optional.
3. [Install dcm2niix](../../00-installation/README.md#stage-software) and check that `command -v dcm2niix` prints its path.

## Choose the input and output folders

The [Step 2 command](../README.md#run) writes to `NIFTI_DIR`, which defaults to `$ADNI_WORK_DIR/nifti_from_dicom/`. To change either location, use the same `REPO` and `ADNI_WORK_DIR` settings and replace the example paths below. The positional folder after the study is the **output**. The `--dicom` option selects the **input**.

```sh
NIFTI_DIR="$ADNI_WORK_DIR/revised NIfTI"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/02-dicom-to-nifti/code/02_00_convert_dicom.py" \
  "$ADNI_WORK_DIR" "$NIFTI_DIR" --dicom "/path/to/extracted/DICOMs"
```

Choose a new output folder. Relative paths start in the current working directory. Each [participant folder](../README.md#participant-folders) contains `EPI/` for resting-state fMRI and `T1/` for structural images. Filenames retain the acquisition date and Image ID so scans acquired on the same day remain distinguishable.

## Check the conversion before continuing

Compare the reported count with the number of selected Image IDs. Open `sourcedata/conversion/conversion-audit.tsv` under the NIfTI output folder and check each row.

| Status | What to check |
|---|---|
| `converted` | Check the image at `original_nifti` and the matching JSON file. |
| `missing_dicom` | Locate the selected Image ID in the download and check the root supplied to `--dicom`. |
| `held` | Read `reason` and compare `dicom_source_dirs` with the [source and conversion records](02_04_convert_dicom.md#review-source-and-conversion-evidence). |

An incomplete conversion returns a nonzero exit status and keeps successful outputs. Correct the input and retry in a fresh destination. Keep the original conversion records with the images.

## Conversion records

The [Step 2 command](../code/README.md) calls the [DICOM converter](../../03-bids/code/_02_03_convert_dicom.py) to check each series, run dcm2niix and record file hashes. Keep the conversion records with the participant folders.
