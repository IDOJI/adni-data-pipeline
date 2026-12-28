# 🟥 Step 2 · Convert DICOM scans to NIfTI

## 🟩 Purpose

Convert the resting-state fMRI and T1-weighted DICOM series selected in [Step 1](../01-selection/README.md) into NIfTI images (`.nii.gz`) and JSON metadata (`.json`) in a separate folder for each participant.

<a id="input"></a><a id="download-folders"></a>

## 🟩 Required inputs

Keep the Step 1 selection receipt in the study folder. Extract the [DICOM downloads](../01-selection/README.md#download-folders) under `LONI_download/sourcedata/` and [install dcm2niix](../00-installation/README.md#stage-software).

<a id="run"></a>

## 🟩 Run

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/02-dicom-to-nifti/code/02_00_convert_dicom.py" "$ADNI_WORK_DIR"
```

If the DICOMs are elsewhere, append `--dicom "/path/to/downloads"`. [Change the output folder](docs/02_00_convert_dicom.md#choose-the-input-and-output-folders)

<a id="results"></a>

## 🟩 Expected outputs

<a id="participant-folders"></a>

The default output is `$ADNI_WORK_DIR/nifti_from_dicom/`. Each participant has an `EPI/` folder for resting-state fMRI and a `T1/` folder for structural scans. Each NIfTI/JSON pair keeps its acquisition date and Image ID.

```text
nifti_from_dicom/
└── 123_S_4567/
    ├── EPI/
    │   ├── 123_S_4567_EPI_2020-01-01_I801.nii.gz
    │   └── 123_S_4567_EPI_2020-01-01_I801.json
    └── T1/
        ├── 123_S_4567_T1_2020-01-04_I902.nii.gz
        └── 123_S_4567_T1_2020-01-04_I902.json
```

## 🟩 Verify

Compare the converted count with the requested count. Check `sourcedata/conversion/conversion-audit.tsv` inside the output folder for missing or held series. Each selected acquisition needs its own image and matching sidecar.

## 🟩 Next step

[Step 3](../03-bids/README.md)

<a id="code-and-guides"></a>

# 🟥 References

[Code](code/) · [Step 2 guide](docs/02_00_convert_dicom.md) · [DICOM evidence](docs/02_04_convert_dicom.md#review-source-and-conversion-evidence)
