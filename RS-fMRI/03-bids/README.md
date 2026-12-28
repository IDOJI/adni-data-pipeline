# 🟥 Step 3 · Convert NIfTI to BIDS

## 🟩 Purpose

Organize the Step 2 images into one BIDS session per selected BOLD–T1w pair and verify both images before preprocessing.

<a id="input"></a>

## 🟩 Required inputs

- [Step 1](../01-selection/README.md#results) provides the selection receipt (`01-selection/images/07.run-manifest.json`) and pair mapping (`metadata/bids_session_mapping.tsv`).
- [Step 2](../02-dicom-to-nifti/README.md#results) provides the NIfTI images and JSON files in each participant’s `EPI/` and `T1/` folders.

<a id="convert-downloaded-dicoms-into-participant-folders"></a><a id="dicom-to-nifti"></a>

<a id="run"></a>

## 🟩 Run

[Set up Python](../support/docs/00_03_installation.md#install-the-python-environment) once. After a code update, both `convert` and `bind` automatically restore missing Python module links before loading the BIDS code. Use the same [study folder](../support/docs/00_04_setup.md) throughout. These defaults preserve paths already set in this terminal.

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
```

<a id="set-the-bids-path"></a><a id="organize-the-converted-images-as-bids"></a><a id="nifti-to-bids"></a>

### 🟨 Build the BIDS dataset

- `NIFTI_DIR` is the [Step 2 output folder](../02-dicom-to-nifti/README.md#participant-folders). In a new terminal, set it to the folder you used in Step 2.

```sh
NIFTI_DIR="${NIFTI_DIR:-$ADNI_WORK_DIR/nifti_from_dicom}"
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" convert "$NIFTI_DIR"
```

`convert` creates `$ADNI_WORK_DIR/bids/`. If that folder already exists, [choose a fresh destination](docs/02_00_prepare_bids.md#choose-a-revised-bids-destination).

<a id="verify-the-boldt1w-pairs"></a>

### 🟨 Verify BOLD–T1w pairs

Review `bids/sourcedata/conversion/conversion-audit.tsv`. Then run `bind` to check each pair against the Step 1 selection and the file hashes recorded by `convert`.

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" bind
```

<a id="results"></a>

## 🟩 Expected outputs

Each approved pair becomes one BIDS session named with both Image IDs. `convert` automatically generates the metadata files at the BIDS root.

In the example below, the identifiers are:

- **🔵 Subject ID:** the source ADNI Subject ID (PTID) is `123_S_4567`. Its BIDS subject label is `123S4567`, with the underscores removed, so the participant directory is `sub-123S4567/`.
- **🟠 EPI Image ID:** `801`, encoded in the session label as `EPII801`.
- **🟣 T1w Image ID:** `902`, encoded in the session label as `T1I902`.

The `sub-` and `ses-` prefixes mark BIDS subject and session labels. The session label `ses-EPII801T1I902` therefore identifies one EPI/T1w pair for subject `123S4567`; the filenames repeat those subject and session labels.

GitHub does not support arbitrary text colors inside a fenced code block, so distinct colored circle markers call out the identifier roles in the tree. The markers are annotations, not part of the BIDS paths or filenames.

```text
bids/
├── dataset_description.json
├── participants.tsv
└── sub-123S4567/                     🔵 Subject ID: 123S4567
    └── ses-EPII801T1I902/            🟠 EPI ID: 801 · 🟣 T1w ID: 902
        ├── func/
        │   ├── sub-123S4567_ses-EPII801T1I902_task-rest_bold.nii.gz
        │   └── sub-123S4567_ses-EPII801T1I902_task-rest_bold.json
        └── anat/
            ├── sub-123S4567_ses-EPII801T1I902_T1w.nii.gz
            └── sub-123S4567_ses-EPII801T1I902_T1w.json
```

The default `bind` writes the execution manifest and `02-bids/binding/07.binding-receipt.json`.

## 🟩 Verify

Read `02-bids/binding/04.epi-execution-manifest.csv` for the readiness decision on each pair. Only pairs marked `PREPROCESSING_READY` can proceed.

`bind` skips each pair whose BOLD JSON lacks a valid `PhaseEncodingDirection`. It appends the Image IDs and reason to `metadata/pipeline_errors.xlsx`. Other verified pairs can proceed. If none qualify, `bind` reports an error after recording the skips. [Restore a missing direction](docs/02_00_prepare_bids.md#restore-a-missing-phase-encoding-direction)

## 🟩 Next step

Use [Step 4](../04-preprocessing/README.md) for the default binding. If you changed the dataset or binding path, [supply both paths together](../04-preprocessing/README.md#revised-binding).

<a id="code-and-guides"></a>

# 🟥 References

[Code](code/) · [Stage guide](docs/02_00_prepare_bids.md) · [All guides](docs/)

[Review historical Clinica conversions](docs/02_09_review_historical_clinica.md)

Scripts 02.06–02.18 are unchanged and 02.01–02.02 and 02.04–02.05 are adapted from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
