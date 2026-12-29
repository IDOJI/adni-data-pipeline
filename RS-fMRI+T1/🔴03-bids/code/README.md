# Step 3 · Scripts

| Origin<br>🟢 statMIND<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [02_00_prepare_bids.py](02_00_prepare_bids.py) | **Default** · entry point | [Build BIDS sessions and record the paths.](#script-02-00) |
| 🟡 | [_02_25_original_to_bids.py](_02_25_original_to_bids.py) | **Default** · Step 3 | [Build BIDS sessions from participant folders.](#script-02-25) |
| 🟢 | [02_01_create_dicom_dir_csv.sh](02_01_create_dicom_dir_csv.sh) | As needed · DICOM inventory | [List extracted DICOM directories.](#script-02-01) |

<a id="script-02-00"></a>

## [02_00_prepare_bids.py](02_00_prepare_bids.py)

Find the participant folders and choose a new BIDS destination on the same filesystem.

<a id="script-02-25"></a>

## [_02_25_original_to_bids.py](_02_25_original_to_bids.py)

Pair scans by filename, preserve the original JSON, add BIDS metadata and rename the NIfTI files.

<a id="script-02-01"></a>

## [02_01_create_dicom_dir_csv.sh](02_01_create_dicom_dir_csv.sh)

Inventory the subject, series, date and Image ID folders under one extracted ADNI directory.
