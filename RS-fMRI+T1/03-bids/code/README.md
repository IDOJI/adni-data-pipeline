# Step 3 · Scripts

| Origin<br>🟢 statMIND<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [02_00_prepare_bids.py](02_00_prepare_bids.py) | **Default** · entry point | [Build BIDS sessions and record conversion evidence.](#script-02-00) |
| 🟡 | [_02_03_convert_dicom.py](_02_03_convert_dicom.py) | **Default** · Step 2 | [Convert selected DICOM series with dcm2niix.](#script-02-03) |
| 🟡 | [_02_25_original_to_bids.py](_02_25_original_to_bids.py) | **Default** · Step 3 | [Build BIDS sessions from participant folders.](#script-02-25) |
| 🟢 | [02_01_create_dicom_dir_csv.sh](02_01_create_dicom_dir_csv.sh) | As needed · DICOM inventory | [List extracted DICOM directories.](#script-02-01) |

<a id="script-02-00"></a>

## [02_00_prepare_bids.py](02_00_prepare_bids.py)

Organize the selected images in BIDS and record the dataset for Step 4A.

<a id="script-02-03"></a>

## [_02_03_convert_dicom.py](_02_03_convert_dicom.py)

Match each source series to an Image ID and record the NIfTI and JSON hashes. Direct conversion to BIDS uses `--dicom`.

<a id="script-02-25"></a>

## [_02_25_original_to_bids.py](_02_25_original_to_bids.py)

Use the Step 1 mapping to place the selected EPI and T1w files in each session. A shared T1w appears at each paired path.

<a id="script-02-01"></a>

## [02_01_create_dicom_dir_csv.sh](02_01_create_dicom_dir_csv.sh)

Inventory the subject, series, date and Image ID folders under one extracted ADNI directory.
