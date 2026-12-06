# 🟥 02 · Convert DICOM scans to BIDS

<a id="input"></a>

## 🟩 Input

Use extracted ADNI DICOMs under `LONI_download/sourcedata/` with the stage 01 selection, or start with a folder containing participant NIfTI/JSON pairs. To verify an existing BIDS dataset, supply the selection and [independent conversion evidence](docs/02_08_verify_image_pairs.md). [DICOM and NIfTI folder examples](docs/02_04_convert_dicom.md)

<a id="run"></a>

## 🟩 Run

Set the paths below and run the commands in the same terminal. The commands use the Python environment under `$REPO/RS-fMRI`. [Python setup instructions](../support/docs/00_03_installation.md#install-the-python-environment)

- **`REPO`** — the existing local `adni-data-pipeline` folder that contains `RS-fMRI/`.
- **`ADNI_WORK_DIR`** — the private study folder from stage 01. Stage 02 writes and verifies the BIDS dataset in `bids/` inside this folder.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
```

<a id="set-the-bids-path"></a><a id="convert-downloaded-dicoms-into-participant-folders"></a>

### 🟨 Convert DICOM to NIfTI

`nifti` saves converted images in `$ADNI_WORK_DIR/nifti_from_dicom/`. To use another folder, pass its path directly after `nifti`. Add `--dicom "/path/to/download"` for downloads elsewhere. [dcm2niix setup](../support/docs/00_03_installation.md#stage-software)

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/02-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" nifti
```

<a id="organize-the-converted-images-as-bids"></a>

### 🟨 Build the BIDS dataset

`convert` reads `$ADNI_WORK_DIR/nifti_from_dicom/`. For converted scans elsewhere, pass their folder directly after `convert`, for example `convert "/path/to/converted scans"`.

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/02-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" convert
```

<a id="verify-the-boldt1w-pairs"></a>

### 🟨 Verify BOLD–T1w pairs

Review `sourcedata/conversion/conversion-audit.tsv` inside BIDS and confirm the source records before binding. For a historical standalone import from participant folders, finish that selection and add `--evidence "/path/to/conversion-hashes.csv"` with an independent record outside BIDS.

If a BOLD sidecar lacks a valid `PhaseEncodingDirection`, `bind` reports the image, records it in `metadata/pipeline_errors.xlsx` and skips its pair. Verified pairs can continue to stage 03. If every pair is held, `bind` exits with an error.

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/02-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" bind
```

<a id="results"></a>

## 🟩 Results

`nifti` writes `nifti_from_dicom/<PTID>/{EPI,T1}/` by default, naming each scan with its own date and Image ID. `convert` reads the Stage 1 session mapping and writes one BOLD and one T1w under `bids/sub-<PTID without underscores>/ses-EPII<epi digits>T1I<t1 digits>/`. `bind` writes the execution manifest and `02-bids/binding/07.binding-receipt.json`.

## 🟩 Code and guides

[Code](code/) · [Stage guide](docs/02_00_prepare_bids.md) · [All guides](docs/)

[Review historical Clinica conversions](docs/02_09_review_historical_clinica.md)

Scripts 02.06–02.18 are unchanged and 02.01–02.02 and 02.04–02.05 are adapted from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
