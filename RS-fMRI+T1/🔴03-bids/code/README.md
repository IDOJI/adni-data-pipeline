# 🟥 Step 3 · Scripts

| Origin<br>🟢 statMIND<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [02_00_prepare_bids.py](02_00_prepare_bids.py) | **Default** · entry point | [Build BIDS sessions and record the paths.](#script-02-00) |
| 🟡 | [_02_25_original_to_bids.py](_02_25_original_to_bids.py) | **Default** · Step 3 | [Build BIDS sessions from participant folders.](#script-02-25) |
| 🟢 | [02_01_create_dicom_dir_csv.sh](02_01_create_dicom_dir_csv.sh) | As needed · DICOM inventory | [List extracted DICOM directories.](#script-02-01) |

<a id="script-02-00"></a>

## 🟩 [02_00_prepare_bids.py](02_00_prepare_bids.py)

Pass the study folder followed by the Step 2 folder containing the NIfTI and JSON pairs. Use `--bids` to select a new or empty output folder.

<a id="script-02-25"></a>

## 🟩 [_02_25_original_to_bids.py](_02_25_original_to_bids.py)

Use the verified pairing records when available, copy the images and preserve the original JSON. For imports without verified records, use the nearest unique T1w within `--max-pair-days` (default 28) for each EPI. Use the [participant record rules](../../support/pipeline/_participant_metadata.py) to add reciprocal Image IDs to BIDS sidecars and record each session in the participant’s mapping.

<a id="script-02-01"></a>

## 🟩 [02_01_create_dicom_dir_csv.sh](02_01_create_dicom_dir_csv.sh)

Inventory the subject, series, date and Image ID folders under one extracted ADNI directory.
