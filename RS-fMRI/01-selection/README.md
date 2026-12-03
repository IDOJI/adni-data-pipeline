# 🟥 01 · Select resting-state fMRI and T1-weighted scans

## 🟩 Overview

Pair resting-state BOLD with T1w using the IDA collections `collections/EPI.csv` and `collections/T1.csv` and the ADNI quality tables in `LONI_download/clindata/`.

## 🟩 Set local paths

Set `ADNI_WORK_DIR` to the private folder containing `collections/` and `LONI_download/`. If your checkout is elsewhere, update `REPO`. Run both blocks in the same terminal.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
RSFMRI="$REPO/RS-fMRI"
[ -e "$REPO/.git" ] || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
```

On first use, [install the Python environment](../support/docs/00_03_installation.md#install-the-python-environment) and [set up the study folder](../support/docs/00_04_setup.md#choose-a-home-for-your-data).

## 🟩 Select image IDs

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/01-selection/code/01_00_select_scans.py" "$ADNI_WORK_DIR"
```

## 🟩 Review the download list

Review uncertain pairs in `01-selection/images/05.pairing-review.csv`. Use `09.download-candidates.txt` in that folder to download the selected Image IDs.

[Code](code/) · [Guide](docs/01_00_select_scans.md)
