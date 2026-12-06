# 01 · Select resting-state fMRI and T1-weighted scans

Place the IDA collections in `$ADNI_WORK_DIR/collections/{T1,EPI}.csv` and the applicable ADNI quality tables in `$ADNI_WORK_DIR/LONI_download/clindata/`. Include age for scanner harmonization. [Source tables](01_02_check_source_quality.md)

[Run this stage](../README.md)

Download the Image IDs in `01-selection/images/09.download-candidates.txt`. Each selected pair has one row in `metadata/selected_subject_list.csv` and `metadata/bids_session_mapping.tsv`. A T1 used by multiple EPI scans appears once in the download list. Review uncertain pairs in `01-selection/images/05.pairing-review.csv` and QC holds in `01-selection/images/10.download-for-qc-review.csv`. [Step 2 · Convert DICOM scans to NIfTI](../../02-bids/docs/02_04_convert_dicom.md) · [Step 3 · Convert NIfTI to BIDS](../../02-bids/README.md)

## Scripts

<!-- scripts -->
| Order | Code | Task | Input | Output |
|---|---|---|---|---|
| 01.00 | <a id="script-01-00"></a>[01_00_select_scans.py](../code/01_00_select_scans.py) | Run source QC and scan selection to produce the IDA download list. | IDA collections and QC tables | Download IDs and reviewed pairs |
| 01.01 | <a id="script-01-01"></a>[01_01_audit_source_qc.py](../code/source_qc/01_01_audit_source_qc.py) | Audit ADNI quality grades and scan deletion records before selection. | Quality tables and scan registry | Source-QC bundle |
| 01.02 | <a id="script-01-02"></a>[01_02_qc_registry.py](../code/source_qc/01_02_qc_registry.py) | Match source quality and deletion records to individual scans. | Source quality rows | Scan-level QC matches |
| 01.03 | <a id="script-01-03"></a>[01_03_nfq_quality.py](../code/source_qc/01_03_nfq_quality.py) | Match NFQ quality grades to BOLD scans and flag ambiguous matches. | NFQ records | Linked radiology grades |
| 01.04 | <a id="script-01-04"></a>[01_04_select_images.py](../code/image_selection/01_04_select_images.py) | Apply QC and pairing rules to classify IDA images for download or review. | Collections and QC bundle | Selection manifest |
| 01.05 | <a id="script-01-05"></a>[01_05_selection_identity.py](../code/image_selection/01_05_selection_identity.py) | Normalize image IDs and acquisition dates across source tables. | IDA identifiers and dates | Normalized keys |
| 01.06 | <a id="script-01-06"></a>[01_06_series_evidence.py](../code/image_selection/01_06_series_evidence.py) | Identify resting BOLD and T1w series and flag conflicting scanner metadata. | Series metadata | Eligible acquisition series |
| 01.07 | <a id="script-01-07"></a>[01_07_pair_scans.py](../code/image_selection/01_07_pair_scans.py) | Propose T1w references for each EPI scan using acquisition dates and source QC. | EPI and structural candidates | Dated EPI–T1 pairs |
| 01.08 | <a id="script-01-08"></a>[01_08_reconcile.py](../code/image_selection/01_08_reconcile.py) | Compare legacy image lists with the current IDA inventory when requested. | Previous and current IDs | Reconciliation report |
<!-- /scripts -->

## 🟩 Code relationships

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project · Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

### 🟨 Scan selection

On a rerun, the entry point can verify an existing selection receipt with [02_20](../../02-bids/code/bids_identity/02_20_bind_images.py).

[![01_00 calls source QC, then image selection. Optional legacy reconciliation reads the selection files and shares the identity helpers.](../../../.github/diagrams/01_00_code_selection.png)](../../../.github/diagrams/01_00_code_selection.png)

[Mermaid source](../../../.github/diagrams/01_00_code_selection.mmd)

[All stage guides](./)
