# 01 · Select resting-state fMRI and T1-weighted scans

Place the IDA collections in `$ADNI_WORK_DIR/collections/{T1,EPI}.csv` and the applicable ADNI quality tables in `$ADNI_WORK_DIR/LONI_download/clindata/`. Include age for scanner harmonization. [Source tables](01_02_check_source_quality.md)

[Run this stage](../README.md)

Download the Image IDs in `01-selection/images/09.download-candidates.txt`. Review uncertain pairs in `05.pairing-review.csv` and QC holds in `10.download-for-qc-review.csv`. [02 · Convert DICOM scans to BIDS](../../02-bids/README.md)

## Scripts

<!-- scripts -->
| Order | Code | Task | Input | Output |
|---|---|---|---|---|
| 01.00 | [01_00_select_scans.py](../code/01_00_select_scans.py) | Select scans and record eligible EPI–T1w pairs. | IDA collections and QC tables | Download IDs and reviewed pairs |
| 01.01 | [01_01_audit_source_qc.py](../code/source_qc/01_01_audit_source_qc.py) | Audit source quality and deletion records. | Quality tables and scan registry | Source-QC bundle |
| 01.02 | [01_02_qc_registry.py](../code/source_qc/01_02_qc_registry.py) | Match ADNI quality records to scans. | Source quality rows | Scan-level QC matches |
| 01.03 | [01_03_nfq_quality.py](../code/source_qc/01_03_nfq_quality.py) | Match neuroradiology grades to scan records. | NFQ records | Linked radiology grades |
| 01.04 | [01_04_select_images.py](../code/image_selection/01_04_select_images.py) | Apply selection rules to IDA collections. | Collections and QC bundle | Selection manifest |
| 01.05 | [01_05_selection_identity.py](../code/image_selection/01_05_selection_identity.py) | Normalize image IDs and acquisition dates. | IDA identifiers and dates | Normalized keys |
| 01.06 | [01_06_series_evidence.py](../code/image_selection/01_06_series_evidence.py) | Identify eligible acquisition series. | Series metadata | Eligible acquisition series |
| 01.07 | [01_07_pair_scans.py](../code/image_selection/01_07_pair_scans.py) | Pair EPI and T1w acquisitions by date. | EPI and structural candidates | Dated EPI–T1 pairs |
| 01.08 | [01_08_reconcile.py](../code/image_selection/01_08_reconcile.py) | Compare a previous download list with the selected IDs. | Previous and current IDs | Reconciliation report |
<!-- /scripts -->

[All stage guides](./)
