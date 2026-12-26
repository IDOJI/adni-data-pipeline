# 🟥 Step 3 · Convert NIfTI to BIDS

## 🟩 Purpose

Create one BIDS session per selected pair and verify both source identities before preprocessing. For existing ADNI BIDS, skip conversion and [verify the pairs](#verify-the-boldt1w-pairs).

<a id="input"></a>

## 🟩 Required inputs

Use the receipt and mapping from [Step 1](../01-selection/README.md). Each new BIDS session needs NIfTI/JSON files in the participant’s `EPI/` and `T1/` folders from [Step 2](../02-dicom-to-nifti/README.md) or an extracted `Original.zip`.

<a id="convert-downloaded-dicoms-into-participant-folders"></a><a id="dicom-to-nifti"></a>

For existing BIDS, supply the reviewed selection and [conversion evidence](docs/02_08_verify_image_pairs.md). [External BIDS paths](../support/docs/00_04_setup.md#external-bids)

<a id="run"></a>

## 🟩 Run

[Set up Python](../support/docs/00_03_installation.md#install-the-python-environment) once. Use the same [study folder](../support/docs/00_04_setup.md) throughout. These defaults preserve paths already set in this terminal.

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
```

<a id="set-the-bids-path"></a><a id="organize-the-converted-images-as-bids"></a><a id="nifti-to-bids"></a>

### 🟨 Build the BIDS dataset

Choose **one** conversion command below. Both require the Step 1 receipt and `metadata/bids_session_mapping.tsv` and write to a new `$ADNI_WORK_DIR/bids/`. If that folder already exists, [choose a fresh destination](docs/02_00_prepare_bids.md#choose-a-revised-bids-destination).

Both commands keep the BOLD JSON direction as supplied. To [restore a missing direction](docs/02_00_prepare_bids.md#restore-a-missing-phase-encoding-direction), append `--mayo-qc "$ADNI_WORK_DIR/LONI_download/clindata/MAYO_GO2.csv"` to your chosen conversion command.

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

<a id="verify-the-boldt1w-pairs"></a>

### 🟨 Verify BOLD–T1w pairs

Review `bids/sourcedata/conversion/conversion-audit.tsv` before binding the converted pairs. For an external conversion, place the independent hashes in `review/conversion-hashes.csv` or add `--evidence "/path/to/conversion-hashes.csv"`. Use `--selection` for a receipt stored elsewhere.

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" bind
```

<a id="results"></a>

## 🟩 Expected outputs

Each approved pair becomes one BIDS session named with both Image IDs. `convert` automatically generates the metadata files at the BIDS root.

In the example below, the identifiers are:

- **🔵 Subject ID:** the source ADNI Subject ID (PTID) is `999_S_9999`. Its BIDS subject label is `999S9999`, with the underscores removed, so the participant directory is `sub-999S9999/`.
- **🟠 EPI Image ID:** `901`, encoded in the session label as `EPII901`.
- **🟣 T1w Image ID:** `902`, encoded in the session label as `T1I902`.

The `sub-` and `ses-` prefixes mark BIDS subject and session labels. The session label `ses-EPII901T1I902` therefore identifies one EPI/T1w pair for subject `999S9999`; the filenames repeat those subject and session labels.

GitHub does not support arbitrary text colors inside a fenced code block, so distinct colored circle markers call out the identifier roles in the tree. The markers are annotations, not part of the BIDS paths or filenames.

```text
bids/
├── dataset_description.json
├── participants.tsv
└── sub-999S9999/                     🔵 Subject ID: 999S9999
    └── ses-EPII901T1I902/            🟠 EPI ID: 901 · 🟣 T1w ID: 902
        ├── func/
        │   ├── sub-999S9999_ses-EPII901T1I902_task-rest_bold.nii.gz
        │   └── sub-999S9999_ses-EPII901T1I902_task-rest_bold.json
        └── anat/
            ├── sub-999S9999_ses-EPII901T1I902_T1w.nii.gz
            └── sub-999S9999_ses-EPII901T1I902_T1w.json
```

The default `bind` writes the execution manifest and `02-bids/binding/07.binding-receipt.json`.

## 🟩 Verify

Read `02-bids/binding/04.epi-execution-manifest.csv` for the readiness decision on each pair. Only pairs marked `PREPROCESSING_READY` can proceed.

`bind` skips each pair whose BOLD JSON lacks a valid `PhaseEncodingDirection`. It appends the Image IDs and reason to `metadata/pipeline_errors.xlsx`. Other verified pairs can proceed. If none qualify, `bind` reports an error after recording the skips.

## 🟩 Next step

Use [Step 4](../04-preprocessing/README.md) for the default binding. If you changed the dataset or binding path, [supply both paths together](../04-preprocessing/README.md#revised-binding).

<a id="code-and-guides"></a>

[Code](code/) · [Stage guide](docs/02_00_prepare_bids.md) · [All guides](docs/)

[Review historical Clinica conversions](docs/02_09_review_historical_clinica.md)

Scripts 02.06–02.18 are unchanged and 02.01–02.02 and 02.04–02.05 are adapted from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
