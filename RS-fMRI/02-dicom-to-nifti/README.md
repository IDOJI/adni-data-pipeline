# 📦 Step 2 · Convert DICOM scans to NIfTI

## Input

Use the DICOM series downloaded for the Image IDs selected in [Step 1](../01-selection/README.md). If you already have NIfTI and JSON files from `Original.zip`, start at [Step 3 · Convert NIfTI to BIDS](../03-bids/README.md#run).

<a id="download-folders"></a>

### Download folders

Extract the downloads under `$ADNI_WORK_DIR/LONI_download/sourcedata/`. The following examples show two selected series within that root.

```text
batch-a/ADNI/999_S_9999/Resting_State/2020-01-01_12_00/I901/
batch-b/ADNI/999_S_9999/MPRAGE/2020-01-04_12_31_36.0/I902/
```

<a id="run"></a>

## Run

[Install dcm2niix](../support/docs/00_03_installation.md#stage-software) and set the two paths in the same terminal. [Python setup](../support/docs/00_03_installation.md#install-the-python-environment)

- **`REPO`** — the existing local `adni-data-pipeline` checkout.
- **`ADNI_WORK_DIR`** — the private study folder containing the Step 1 selection and the extracted DICOMs.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
```

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/02-dicom-to-nifti/code/02_00_convert_dicom.py" "$ADNI_WORK_DIR"
```

To choose the output folder, pass its path just after `"$ADNI_WORK_DIR"`. For DICOM downloads elsewhere, append `--dicom "/path/to/downloads"`. This can point to the common download root or a single participant folder.

<a id="participant-folders"></a>

## Results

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

Pass this folder to [Step 3 · Convert NIfTI to BIDS](../03-bids/README.md#run).

## Code and guides

[Code](code/) · [Step guide](docs/02_00_convert_dicom.md) · [DICOM evidence](../03-bids/docs/02_04_convert_dicom.md#review-source-and-conversion-evidence)
