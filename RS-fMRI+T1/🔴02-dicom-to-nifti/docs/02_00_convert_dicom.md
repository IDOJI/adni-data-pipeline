# Choose conversion paths and inspect the results

## Choose the input and output folders

The [DICOM converter](../code/_02_03_convert_dicom.py) reads the [extracted DICOMs](02_02_download_images.md) recursively. In the [Step 2 command](../README.md#run), pass the new output folder after the study path and the input folder after `--dicom`.

```sh
NIFTI_DIR="$ADNI_WORK_DIR/revised NIfTI"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴02-dicom-to-nifti/code/02_00_convert_dicom.py" \
  "$ADNI_WORK_DIR" "$NIFTI_DIR" --dicom "/path/to/extracted/DICOMs"
```

Relative paths start in the current working directory. Use `--selection PATH` if `01-selection/images/07.run-manifest.json` is elsewhere.

## Participant folders

The default output is `$ADNI_WORK_DIR/Step2_dcm to nifti/`. Filenames retain the acquisition date and Image ID, including for repeat scans on the same day.

```text
Step2_dcm to nifti/
└── 123_S_4567/
    ├── EPI/
    │   ├── 123_S_4567_EPI_2020-01-01_I801.nii.gz
    │   └── 123_S_4567_EPI_2020-01-01_I801.json
    └── T1/
        ├── 123_S_4567_T1_2020-01-04_I902.nii.gz
        └── 123_S_4567_T1_2020-01-04_I902.json
```

## Check the conversion before continuing

Compare the converted count with the number of distinct selected Image IDs. Keep `sourcedata/conversion/` with the images and `metadata/nifti.json` in the study folder. JSON sidecars retain the original dcm2niix bytes. If the counts differ, [review the audit and retry](02_04_convert_dicom.md#review-source-and-conversion-evidence).
