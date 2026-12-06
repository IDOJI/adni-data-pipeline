# 🟥 01 · Select resting-state fMRI and T1-weighted scans

<a id="input"></a>

## 🟩 Input

In your [private study folder](../support/docs/00_04_setup.md), place the ADNI IDA collections at `collections/EPI.csv` and `collections/T1.csv`, and the acquisition and quality tables under `LONI_download/clindata/`.

<a id="run"></a>

## 🟩 Run

Set `REPO` and `ADNI_WORK_DIR` to your local paths and run the blocks in the same terminal. On a new checkout, [install the Python environment](../support/docs/00_03_installation.md#install-the-python-environment) after cloning.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
RSFMRI="$REPO/RS-fMRI"
[ -e "$REPO/.git" ] || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
```

<a id="select-image-ids"></a>

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/01-selection/code/01_00_select_scans.py" "$ADNI_WORK_DIR"
```

<a id="results"></a>

## 🟩 Results

Review proposed BOLD–T1w pairs in `01-selection/images/05.pairing-review.csv`. The same folder contains `09.download-candidates.txt` for IDA and `07.run-manifest.json` to verify the downloaded images.

## 🟩 Code and guides

[Code](code/) · [Stage guide](docs/01_00_select_scans.md) · [All guides](docs/)
