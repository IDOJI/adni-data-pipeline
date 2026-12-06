# 🟥 Step 1 · Select resting-state fMRI and T1-weighted scans

<a id="input"></a>

## 🟩 Input

In your [private study folder](../support/docs/00_04_setup.md), place the ADNI IDA collections at `collections/EPI.csv` and `collections/T1.csv`, and the acquisition and quality tables under `LONI_download/clindata/`.

<a id="run"></a>

## 🟩 Run

Set the paths below and run the commands in the same terminal. The commands use the Python environment under `$REPO/RS-fMRI`. [Python setup instructions](../support/docs/00_03_installation.md#install-the-python-environment)

- **`REPO`** — the existing local `adni-data-pipeline` folder that contains `RS-fMRI/`.
- **`ADNI_WORK_DIR`** — the private study folder that contains `collections/` and `LONI_download/`. The selection command takes this folder.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
```

<a id="select-image-ids"></a>

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/01-selection/code/01_00_select_scans.py" "$ADNI_WORK_DIR"
```

<a id="results"></a>

## 🟩 Results

Open `metadata/selected_subject_list.csv` for one row per selected EPI–T1 pair. Use `01-selection/images/09.download-candidates.txt` to retrieve their unique Image IDs from ADNI IDA. The selection receipt binds the download list and `metadata/bids_session_mapping.tsv`, which records the two acquisition dates and their BIDS session. Review unresolved cases in `01-selection/images/05.pairing-review.csv`.

Continue to [Step 2](../02-bids/docs/02_04_convert_dicom.md) for DICOMs or [Step 3](../02-bids/README.md) for existing NIfTI/JSON files.

## 🟩 Code and guides

[Code](code/) · [Stage guide](docs/01_00_select_scans.md) · [All guides](docs/)
