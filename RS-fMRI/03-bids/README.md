# 🟥 Step 3 · Convert NIfTI to BIDS

<a id="input"></a>

## 🟩 Input

Use the Image ID mapping from [Step 1](../01-selection/README.md) and the participant NIfTI/JSON folders from [Step 2](../02-dicom-to-nifti/README.md) or an extracted `Original.zip`. Each participant folder contains `EPI/` and `T1/` subfolders. For an existing BIDS dataset, start with [pair verification](#verify-the-boldt1w-pairs).

<a id="convert-downloaded-dicoms-into-participant-folders"></a><a id="dicom-to-nifti"></a>

If you have DICOMs, start with [Step 2 · Convert DICOM scans to NIfTI](../02-dicom-to-nifti/README.md#run).

<a id="run"></a>

## 🟩 Run

Set the paths below and run the commands in the same terminal. The commands use the Python environment under `$REPO/RS-fMRI`. [Python setup instructions](../support/docs/00_03_installation.md#install-the-python-environment)

- **`REPO`** — the existing local `adni-data-pipeline` folder that contains `RS-fMRI/`.
- **`ADNI_WORK_DIR`** — the private study folder from Step 1. It contains the selected Image IDs and session mapping. The BIDS output goes in `bids/` inside this folder.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
```

<a id="set-the-bids-path"></a><a id="organize-the-converted-images-as-bids"></a><a id="nifti-to-bids"></a>

### 🟨 Build the BIDS dataset

The `convert` command requires the Step 1 receipt and its `metadata/bids_session_mapping.tsv`. It writes the approved pairs to a new `$ADNI_WORK_DIR/bids/`. If that folder already exists, [choose a fresh destination](docs/02_00_prepare_bids.md#choose-a-revised-bids-destination).

#### Use the default NIfTI output

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" convert
```

#### Use an extracted `Original.zip` or a custom NIfTI folder

Start here if the scans are already converted. Pass the directory whose immediate children are the participant folders. If extraction creates `Original/Original/`, use the inner `Original/` that contains those folders.

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" convert "/path/to/extracted/Original/Original"
```

Each approved pair becomes one BIDS session named with both Image IDs. `convert` automatically generates the metadata files at the BIDS root.

```text
bids/
├── dataset_description.json
├── participants.tsv
└── sub-999S9999/
    └── ses-EPII901T1I902/
        ├── func/
        │   ├── sub-999S9999_ses-EPII901T1I902_task-rest_bold.nii.gz
        │   └── sub-999S9999_ses-EPII901T1I902_task-rest_bold.json
        └── anat/
            ├── sub-999S9999_ses-EPII901T1I902_T1w.nii.gz
            └── sub-999S9999_ses-EPII901T1I902_T1w.json
```

<a id="verify-the-boldt1w-pairs"></a>

### 🟨 Verify BOLD–T1w pairs

Review `bids/sourcedata/conversion/conversion-audit.tsv` before binding the converted pairs. When binding a BIDS dataset imported without a Step 1 receipt, supply the reviewed selection and [independent conversion evidence](docs/02_08_verify_image_pairs.md).

For a missing BOLD `PhaseEncodingDirection`, `convert` checks the matching Mayo GO/2 QC row from Step 1 and maps its AP or PA direction to the NIfTI voxel axis. `bind` holds pairs whose direction remains unresolved and records them in `metadata/pipeline_errors.xlsx`. If every pair is held, `bind` exits with an error. [Direction evidence](docs/02_00_prepare_bids.md#restore-a-missing-phase-encoding-direction)

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" bind
```

<a id="results"></a>

## 🟩 Results

`bind` writes the execution manifest and `02-bids/binding/07.binding-receipt.json`. Pass the same study folder to [Step 4](../04-preprocessing/README.md) to preprocess the verified sessions.

## 🟩 Code and guides

[Code](code/) · [Stage guide](docs/02_00_prepare_bids.md) · [All guides](docs/)

[Review historical Clinica conversions](docs/02_09_review_historical_clinica.md)

Scripts 02.06–02.18 are unchanged and 02.01–02.02 and 02.04–02.05 are adapted from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
