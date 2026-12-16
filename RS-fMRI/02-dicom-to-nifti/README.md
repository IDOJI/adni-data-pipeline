# 🟥 Step 2 · Convert DICOM scans to NIfTI

## 🟩 Purpose

Convert the DICOM series selected in [Step 1](../01-selection/README.md) into participant folders. If you already have NIfTI and JSON files from `Original.zip`, skip to [Step 3](../03-bids/README.md#run).

<a id="input"></a>

## 🟩 Required inputs

Keep the Step 1 receipt and [install dcm2niix](../support/docs/00_03_installation.md#stage-software).

<a id="download-folders"></a>

### 🟨 Download folders

Extract the downloads under `$ADNI_WORK_DIR/LONI_download/sourcedata/`. The following examples show two selected series within that root.

```text
batch-a/ADNI/999_S_9999/Resting_State/2020-01-01_12_00/I901/
batch-b/ADNI/999_S_9999/MPRAGE/2020-01-04_12_31_36.0/I902/
```

<a id="run"></a>

## 🟩 Run

[Set up Python](../support/docs/00_03_installation.md#install-the-python-environment) once. Use the same [study folder](../support/docs/00_04_setup.md) throughout. These defaults preserve paths already set in this terminal.

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
```

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/02-dicom-to-nifti/code/02_00_convert_dicom.py" "$ADNI_WORK_DIR"
```

To choose the output folder, pass its path just after `"$ADNI_WORK_DIR"`. For DICOMs elsewhere, append `--dicom "/path/to/downloads"`. This can point to the common download root or a single participant folder.

<a id="results"></a>

## 🟩 Expected outputs

<a id="participant-folders"></a>

The default output is `$ADNI_WORK_DIR/nifti_from_dicom/`. The participant and modality layout matches the extracted `Original.zip`. Each NIfTI/JSON pair keeps its acquisition date and Image ID.

```text
nifti_from_dicom/
└── 999_S_9999/
    ├── EPI/
    │   ├── 999_S_9999_EPI_2020-01-01_I901.nii.gz
    │   └── 999_S_9999_EPI_2020-01-01_I901.json
    └── T1/
        ├── 999_S_9999_T1_2020-01-04_I902.nii.gz
        └── 999_S_9999_T1_2020-01-04_I902.json
```

## 🟩 Verify

Compare the converted count with the requested count. Check `sourcedata/conversion/conversion-audit.tsv` inside the output folder for missing or held series. Each selected acquisition needs its own image and matching sidecar.

## 🟩 Next step

Use [Step 3](../03-bids/README.md#run) to organize the images as BIDS. If you changed the output folder, pass that same path after `convert`.

<a id="code-and-guides"></a>

[Code](code/) · [Step guide](docs/02_00_convert_dicom.md) · [DICOM evidence](../03-bids/docs/02_04_convert_dicom.md#review-source-and-conversion-evidence)
