# 01 · Choose scans

Place the IDA collections in `$STUDY/collections/{T1,EPI}.csv` and the applicable ADNI quality tables in `$STUDY/LONI_download/clindata/`. Include age for scanner harmonization. [Source tables](source_qc/01_02_check_source_quality.md)

```sh
python 01-selection/01_00_select_scans.py "$STUDY"
```

Download the Image IDs in `01-selection/images/09.download-candidates.txt`. Review uncertain pairs in `05.pairing-review.csv` and QC holds in `10.download-for-qc-review.csv`. [02 · Prepare BIDS](../02-bids/02_00_prepare_bids.md)

## Scripts

<!-- scripts -->
| Order | Code | Task | Input | Output |
|---|---|---|---|---|
| 01.00 | [01_00_select_scans.py](01_00_select_scans.py) | Select scans and record eligible EPI–T1w pairs. | IDA collections and QC tables | Download IDs and reviewed pairs |
| 01.01 | [01_01_audit_source_qc.py](source_qc/01_01_audit_source_qc.py) | Audit source quality and deletion records. | Quality tables and scan registry | Source-QC bundle |
| 01.02 | [01_02_qc_registry.py](source_qc/01_02_qc_registry.py) | Match ADNI quality records to scans. | Source quality rows | Scan-level QC matches |
| 01.03 | [01_03_nfq_quality.py](source_qc/01_03_nfq_quality.py) | Match neuroradiology grades to scan records. | NFQ records | Linked radiology grades |
| 01.04 | [01_04_select_images.py](image_selection/01_04_select_images.py) | Apply selection rules to IDA collections. | Collections and QC bundle | Selection manifest |
| 01.05 | [01_05_selection_identity.py](image_selection/01_05_selection_identity.py) | Normalize image IDs and acquisition dates. | IDA identifiers and dates | Normalized keys |
| 01.06 | [01_06_series_evidence.py](image_selection/01_06_series_evidence.py) | Identify eligible acquisition series. | Series metadata | Eligible acquisition series |
| 01.07 | [01_07_pair_scans.py](image_selection/01_07_pair_scans.py) | Pair EPI and T1w acquisitions by date. | EPI and structural candidates | Dated EPI–T1 pairs |
| 01.08 | [01_08_reconcile.py](image_selection/01_08_reconcile.py) | Compare a previous download list with the selected IDs. | Previous and current IDs | Reconciliation report |
<!-- /scripts -->

[Stage 01 reading order](README.md)
