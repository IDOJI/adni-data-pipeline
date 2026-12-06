# 🟥 03 · Preprocess fMRI with fMRIPrep

<a id="input"></a>

## 🟩 Input

Use `bids/` and the binding receipt at `02-bids/binding/07.binding-receipt.json`. Put `license.txt` and `templateflow/` in the study folder and [load the MRIQC and fMRIPrep images](../support/docs/00_03_installation.md#load-the-stage-03-preprocessing-images).

<a id="input-paths"></a>[Raw BIDS and paired-session trees](docs/03_00_preprocess.md#input-paths) · [External BIDS](../support/docs/00_04_setup.md#external-bids)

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

<a id="run-preprocessing"></a>

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/03-preprocessing/code/03_00_preprocess.py" "$BIDS"
```

<a id="results"></a>

## 🟩 Results

Find the preprocessed images, confounds and participant reports in `derivatives/fmriprep/`. Each functional output keeps the verified Image ID session label. The case archive under `03-imaging/results/<PTID>/<pair>/` retains the MRIQC measures and the preprocessing evidence. Completed pairs are listed in `03-imaging/preprocessed-pairs.json`.

## 🟩 Code and guides

[Code](code/) · [Stage guide](docs/03_00_preprocess.md) · [All guides](docs/) · <a id="processing-order"></a>[Processing diagram](docs/03_00_preprocess.md#processing-order)

<a id="scripts-and-source"></a>[Script table and origins](docs/03_12_script_reference.md)

Scripts 03.12 and 03.14–03.15 are unchanged and 03.07–03.11 and 03.13 are adapted from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
