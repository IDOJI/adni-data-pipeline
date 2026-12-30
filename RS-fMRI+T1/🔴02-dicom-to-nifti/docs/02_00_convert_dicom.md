# Choose conversion paths and inspect the results

## Choose the input and output folders

The [DICOM converter](../code/_02_03_convert_dicom.py) reads the [extracted DICOMs](02_02_download_images.md) recursively. In the [Step 2 command](../README.md#run), change `STEP_NAME` to use a different output folder. Pass the output path after the study path and the input folder after `--dicom`.

```sh
STEP_NAME="revised NIfTI"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴02-dicom-to-nifti/code/02_00_convert_dicom.py" \
  "$ADNI_WORK_DIR" "$ADNI_WORK_DIR/$STEP_NAME" --dicom "/path/to/extracted/DICOMs"
```

Relative paths start in the current working directory. Use `--selection PATH` if `Step01_selection/images/07.run-manifest.json` is elsewhere.

## Participant folders

The [Step 2 Run command](../README.md#run) writes to `$ADNI_WORK_DIR/Step02_dicom-to-nifti/`. In the [Step 3 command](../../🔴03-bids/README.md#run), set `PREVIOUS_STEP` to the folder name you used for `STEP_NAME` here. Filenames retain the acquisition date and Image ID, including for repeat scans on the same day.

```text
Step02_dicom-to-nifti/
└── 123_S_4567/
    ├── EPI/
    │   ├── 123_S_4567_EPI_2020-01-01_I801449.nii.gz
    │   └── 123_S_4567_EPI_2020-01-01_I801449.json
    └── T1/
        ├── 123_S_4567_T1_2020-01-04_I902451.nii.gz
        └── 123_S_4567_T1_2020-01-04_I902451.json
```

## Check the conversion before continuing

Step 3 can process participants whose selected scans all converted while you [review failed pairs](02_04_convert_dicom.md#review-failed-pairs-in-excel) for the others.

Compare the converted count with the number of distinct selected Image IDs. Keep `sourcedata/conversion/` with the images so Step 3 can verify the conversion. JSON sidecars retain the original dcm2niix bytes. If the counts differ, [review the audit and retry](02_04_convert_dicom.md#review-source-and-conversion-evidence).
