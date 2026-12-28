# 🟥 Step 2 · Convert DICOM scans to NIfTI

## 🟩 Purpose

Convert the DICOM series selected in [Step 1](../01-selection/README.md) into participant folders.

<a id="code-and-guides"></a>

## 🟩 References

[Code](code/) · [Step 2 guide](docs/02_00_convert_dicom.md) · [DICOM evidence](docs/02_04_convert_dicom.md#review-source-and-conversion-evidence)

<a id="input"></a>

## 🟩 Required inputs

Keep the Step 1 receipt and [install dcm2niix](../support/docs/00_03_installation.md#stage-software).

<a id="download-folders"></a>

### 🟨 Download folders

Extract the downloads under `$ADNI_WORK_DIR/LONI_download/sourcedata/`. The following examples show two selected series within that root.

```text
batch-a/ADNI/123_S_4567/Resting_State/2020-01-01_12_00/I801/
batch-b/ADNI/123_S_4567/MPRAGE/2020-01-04_12_31_36.0/I902/
```

<a id="run"></a>

## 🟩 Run

[Set up Python](../support/docs/00_03_installation.md#install-the-python-environment) once. Use the same [study folder](../support/docs/00_04_setup.md) throughout. These defaults preserve paths already set in this terminal.

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
```

- Choose a new output folder for all participants. Set `NIFTI_DIR` before running the command to override the default path.

```sh
NIFTI_DIR="${NIFTI_DIR:-$ADNI_WORK_DIR/nifti_from_dicom}"
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/02-dicom-to-nifti/code/02_00_convert_dicom.py" "$ADNI_WORK_DIR" "$NIFTI_DIR"
```

For DICOMs elsewhere, append `--dicom "/path/to/downloads"`. This can point to the common download root or a single participant folder.

<a id="results"></a>

## 🟩 Expected outputs

<a id="participant-folders"></a>

The default output is `$ADNI_WORK_DIR/nifti_from_dicom/`. Each participant has an `EPI/` folder for resting-state fMRI and a `T1/` folder for structural scans. Each NIfTI/JSON pair keeps its acquisition date and Image ID.

In the example ADNI Subject ID (PTID) `123_S_4567`, `123` identifies the site and `4567` identifies the participant. The letter `S` and both underscores are fixed.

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

[Step 3](../03-bids/README.md#run)
