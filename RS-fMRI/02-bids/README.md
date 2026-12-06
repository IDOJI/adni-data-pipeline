# 🟥 02 · Convert DICOM scans to BIDS

<a id="input"></a>

## 🟩 Input

Use extracted ADNI DICOMs under `LONI_download/sourcedata/` with the stage 01 selection, or start with a folder containing participant NIfTI/JSON pairs. To verify an existing BIDS dataset, supply the selection and [independent conversion evidence](docs/02_08_verify_image_pairs.md). [DICOM and NIfTI folder examples](docs/02_04_convert_dicom.md)

<a id="run"></a>

## 🟩 Run

Set `NIFTI_DIR` to the folder where you want to save the converted images. Adjust the study and repository paths and run the blocks in the same terminal. On a new checkout, [install the Python environment](../support/docs/00_03_installation.md#install-the-python-environment) after cloning.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
BIDS="$ADNI_WORK_DIR/bids"
NIFTI_DIR="$ADNI_WORK_DIR/nifti_from_dicom"
RSFMRI="$REPO/RS-fMRI"
[ -e "$REPO/.git" ] || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
```

<a id="set-the-bids-path"></a><a id="convert-downloaded-dicoms-into-participant-folders"></a>

### 🟨 Convert DICOM to NIfTI

Pass the output folder directly after `nifti`. If you omit the folder, the command uses `$ADNI_WORK_DIR/nifti_from_dicom/`. Install [dcm2niix](../support/docs/00_03_installation.md#stage-software). Add `--dicom "/path/to/download"` for downloads elsewhere.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/02-bids/code/02_00_prepare_bids.py" "$BIDS" nifti "$NIFTI_DIR"
```

<a id="organize-the-converted-images-as-bids"></a>

### 🟨 Build the BIDS dataset

Pass the same folder after `convert`. If the scans were converted previously, set `NIFTI_DIR` to their existing location and start here.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/02-bids/code/02_00_prepare_bids.py" "$BIDS" convert "$NIFTI_DIR"
```

<a id="verify-the-boldt1w-pairs"></a>

### 🟨 Verify BOLD–T1w pairs

Review `sourcedata/conversion/conversion-audit.tsv` inside BIDS and confirm the source records before binding. For a historical standalone import from participant folders, finish that selection and add `--evidence "/path/to/conversion-hashes.csv"` with an independent record outside BIDS.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/02-bids/code/02_00_prepare_bids.py" "$BIDS" bind
```

<a id="results"></a>

## 🟩 Results

`nifti` writes `$NIFTI_DIR/<PTID>/{EPI,T1}/`, naming each scan with its own date and Image ID. `convert` reads the Stage 1 session mapping and writes one BOLD and one T1w under `bids/sub-<PTID without underscores>/ses-EPII<epi digits>T1I<t1 digits>/`. `bind` writes the execution manifest and `02-bids/binding/07.binding-receipt.json`.

## 🟩 Code and guides

[Code](code/) · [Stage guide](docs/02_00_prepare_bids.md) · [All guides](docs/)

[Review historical Clinica conversions](docs/02_09_review_historical_clinica.md)

Scripts 02.06–02.18 are unchanged and 02.01–02.02 and 02.04–02.05 are adapted from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
