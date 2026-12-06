# 🟥 02 · Convert DICOM scans to BIDS

<a id="input"></a>

## 🟩 Input

Use extracted ADNI DICOMs under `LONI_download/sourcedata/` with the stage 01 selection, or start with participant NIfTI/JSON pairs in `Original/`. To verify an existing BIDS dataset, supply the selection and [independent conversion evidence](docs/02_08_verify_image_pairs.md). [DICOM and NIfTI folder examples](docs/02_04_convert_dicom.md)

<a id="run"></a>

## 🟩 Run

Set `REPO` and `ADNI_WORK_DIR` to your local paths and run the blocks in the same terminal. On a new checkout, [install the Python environment](../support/docs/00_03_installation.md#install-the-python-environment) after cloning.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
BIDS="$ADNI_WORK_DIR/02-bids/rawdata"
RSFMRI="$REPO/RS-fMRI"
[ -e "$REPO/.git" ] || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
```

<a id="set-the-bids-path"></a><a id="convert-downloaded-dicoms-into-participant-folders"></a>

### 🟨 Convert DICOM to NIfTI

Install [dcm2niix](../support/docs/00_03_installation.md#stage-software). Add `--dicom "/path/to/download"` for downloads elsewhere.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/02-bids/code/02_00_prepare_bids.py" "$BIDS" original
```

<a id="organize-the-converted-images-as-bids"></a>

### 🟨 Build the BIDS dataset

Start here if `Original/` already contains paired NIfTI and JSON files. Set the study path above to its parent, or add `--original "/path/to/Original"`.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/02-bids/code/02_00_prepare_bids.py" "$BIDS" convert
```

<a id="verify-the-boldt1w-pairs"></a>

### 🟨 Verify BOLD–T1w pairs

Review `sourcedata/conversion/conversion-audit.tsv` inside BIDS and confirm the source records before binding. If you ran `convert` without the stage 01 selection, finish that selection and add `--evidence "/path/to/conversion-hashes.csv"` with an independent record outside BIDS.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/02-bids/code/02_00_prepare_bids.py" "$BIDS" bind
```

<a id="results"></a>

## 🟩 Results

`original` writes `Original/<participant>/{EPI,T1}/`. `convert` writes `02-bids/rawdata/`. `bind` writes the execution manifest and `02-bids/binding/07.binding-receipt.json`.

## 🟩 Code and guides

[Code](code/) · [Stage guide](docs/02_00_prepare_bids.md) · [All guides](docs/)

[Review historical Clinica conversions](docs/02_09_review_historical_clinica.md)

Scripts 02.06–02.18 are unchanged and 02.01–02.02 and 02.04–02.05 are adapted from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
