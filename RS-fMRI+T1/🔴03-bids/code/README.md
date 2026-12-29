# Step 3 · Scripts

| Origin<br>🟢 statMIND<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [02_00_prepare_bids.py](02_00_prepare_bids.py) | **Default** · entry point | [Move participant NIfTI/JSON files into BIDS and record their paths.](#script-02-00) |
| 🟡 | [_02_03_convert_dicom.py](_02_03_convert_dicom.py) | **Default** · Step 2 | [Convert selected DICOM series with dcm2niix.](#script-02-03) |
| 🟡 | [_02_25_original_to_bids.py](_02_25_original_to_bids.py) | **Default** · Step 3 | [Build BIDS sessions from participant folders.](#script-02-25) |
| 🟢 | [02_01_create_dicom_dir_csv.sh](02_01_create_dicom_dir_csv.sh) | As needed · DICOM inventory | [List extracted DICOM directories.](#script-02-01) |

<a id="script-02-00"></a>

## [02_00_prepare_bids.py](02_00_prepare_bids.py)

Find the participant folders and choose a new BIDS destination on the same filesystem.

<a id="script-02-03"></a>

## [_02_03_convert_dicom.py](_02_03_convert_dicom.py)

Used by Step 2 to convert DICOM series to participant NIfTI folders and record conversion evidence.

<a id="script-02-25"></a>

## [_02_25_original_to_bids.py](_02_25_original_to_bids.py)

Read subject and Image IDs from paths, pair scans, save the path mapping, then rename the files.

<a id="script-02-01"></a>

## [02_01_create_dicom_dir_csv.sh](02_01_create_dicom_dir_csv.sh)

Inventory the subject, series, date and Image ID folders under one extracted ADNI directory.
