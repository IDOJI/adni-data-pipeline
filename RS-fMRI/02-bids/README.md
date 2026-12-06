# 🟥 02 · Convert DICOM scans to BIDS

<a id="input"></a>

## 🟩 Input

Use extracted ADNI DICOMs under `LONI_download/sourcedata/` with the stage 01 selection, or start with participant NIfTI/JSON pairs in `nifti_from_dicom/`. To verify an existing BIDS dataset, supply the selection and [independent conversion evidence](docs/02_08_verify_image_pairs.md). [DICOM and NIfTI folder examples](docs/02_04_convert_dicom.md)

<a id="run"></a>

## 🟩 Run

Set `REPO` and `ADNI_WORK_DIR` to your local paths and run the blocks in the same terminal. On a new checkout, [install the Python environment](../support/docs/00_03_installation.md#install-the-python-environment) after cloning.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
BIDS="$ADNI_WORK_DIR/bids"
RSFMRI="$REPO/RS-fMRI"
[ -e "$REPO/.git" ] || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
```

<a id="set-the-bids-path"></a><a id="convert-downloaded-dicoms-into-participant-folders"></a>

### 🟨 Convert DICOM to NIfTI

Install [dcm2niix](../support/docs/00_03_installation.md#stage-software). Add `--dicom "/path/to/download"` for downloads elsewhere.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/02-bids/code/02_00_prepare_bids.py" "$BIDS" nifti
```

<a id="organize-the-converted-images-as-bids"></a>

### 🟨 Build the BIDS dataset

Start here if the participant folders already contain converted scans. To use another location, add `--nifti-dir "/path/to/participant/folders"`. The earlier `Original/` directory and `--original` option are also supported.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/02-bids/code/02_00_prepare_bids.py" "$BIDS" convert
```

<a id="verify-the-boldt1w-pairs"></a>

### 🟨 Verify BOLD–T1w pairs

Review `sourcedata/conversion/conversion-audit.tsv` inside BIDS and confirm the source records before binding. For a historical standalone import from participant folders, finish that selection and add `--evidence "/path/to/conversion-hashes.csv"` with an independent record outside BIDS.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/02-bids/code/02_00_prepare_bids.py" "$BIDS" bind
```

<a id="results"></a>

## 🟩 Results

`nifti` writes `nifti_from_dicom/<PTID>/{EPI,T1}/`, naming each scan with its own date and Image ID. `convert` reads the Stage 1 session mapping and writes one BOLD and one T1w under `bids/sub-<PTID without underscores>/ses-EPII<epi digits>T1I<t1 digits>/`. `bind` writes the execution manifest and `02-bids/binding/07.binding-receipt.json`.

## 🟩 Code and guides

[Code](code/) · [Stage guide](docs/02_00_prepare_bids.md) · [All guides](docs/)

[Review historical Clinica conversions](docs/02_09_review_historical_clinica.md)

Scripts 02.06–02.18 are unchanged and 02.01–02.02 and 02.04–02.05 are adapted from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
