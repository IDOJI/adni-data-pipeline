# 🟥 Step 3 · Scripts

## 🟩 Default

Start here once Step 2 has converted the scans you want to organize into a BIDS dataset.

| Script | Description |
|---|---|
| [02_00_prepare_bids.py](02_00_prepare_bids.py) | Build BIDS sessions from Step 2 NIfTI and JSON pairs and record their paths. |

## 🟩 Optional inventory

Use this tool if you need to check which scans are present in an extracted DICOM download.

| Script | Description |
|---|---|
| [02_01_create_dicom_dir_csv.sh](optional/02_01_create_dicom_dir_csv.sh) | List subject, series, date and Image ID folders in extracted DICOM data. |

[Internal files](internal/README.md) · [Guides](../docs/README.md)
