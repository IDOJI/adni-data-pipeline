# 🟥 01 · Choose scans

## 🟩 Overview

Pair resting-state BOLD with T1w using the IDA collections `collections/EPI.csv` and `collections/T1.csv` and the ADNI quality tables in `LONI_download/clindata/`.

## 🟩 Select image IDs

From `RS-fMRI/` after [setup](../support/docs/00_04_setup.md), replace the study folder in the example path. Stage 02 creates `02-bids/rawdata` during conversion.

```sh
.venv/bin/python 01-selection/code/01_00_select_scans.py "/absolute/path/to/my ADNI study/02-bids/rawdata"
```

## 🟩 Review the download list

Review uncertain pairs in `01-selection/images/05.pairing-review.csv`. Use `09.download-candidates.txt` in that folder to download the selected Image IDs.

[Code](code/) · [Guide](docs/01_00_select_scans.md)
