# 🟥 01 · Selection

## 🟩 Overview

Pair resting-state BOLD with T1w using the IDA collections `collections/EPI.csv` and `collections/T1.csv` and the ADNI quality tables in `LONI_download/clindata/`.

## 🟩 Set local paths

Set `REPO` to your local checkout or its new location and `STUDY` to your private study folder outside the repository. Run the blocks in the same terminal.

```sh
REPO="$HOME/adni-data-pipeline"
STUDY="/absolute/path/to/my ADNI study"
BIDS="$STUDY/02-bids/rawdata"
RSFMRI="$REPO/RS-fMRI"
[ -e "$REPO/.git" ] || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
```

On first use, [install the Python environment](../support/docs/00_03_installation.md#install-the-python-environment) and [set up the study folder](../support/docs/00_04_setup.md#choose-a-home-for-your-data).

## 🟩 Select image IDs

The selection command uses `$BIDS` to locate the study’s CSV tables even before the `rawdata` folder exists.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/01-selection/code/01_00_select_scans.py" "$BIDS"
```

## 🟩 Review the download list

Review uncertain pairs in `01-selection/images/05.pairing-review.csv`. Use `09.download-candidates.txt` in that folder to download the selected Image IDs.

[Code](code/) · [Guide](docs/01_00_select_scans.md)
