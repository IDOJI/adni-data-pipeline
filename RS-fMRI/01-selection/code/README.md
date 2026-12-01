| Origin<br>🟢 statMIND<br>🟡 Project | Script | Role |
|:---:|---|---|
| 🟡 | [01_00_select_scans.py](01_00_select_scans.py) | [Run source QC and scan selection to produce the IDA download list.](../docs/01_05_code_relationships.md#script-01-00) |
| 🟡 | [01_01_audit_source_qc.py](source_qc/01_01_audit_source_qc.py) | [Audit ADNI quality grades and scan deletion records before selection.](../docs/01_05_code_relationships.md#script-01-01) |
| 🟡 | [01_02_qc_registry.py](source_qc/01_02_qc_registry.py) | [Match source quality and deletion records to individual scans.](../docs/01_05_code_relationships.md#script-01-02) |
| 🟡 | [01_03_nfq_quality.py](source_qc/01_03_nfq_quality.py) | [Match NFQ quality grades to BOLD scans and flag ambiguous matches.](../docs/01_05_code_relationships.md#script-01-03) |
| 🟡 | [01_04_select_images.py](image_selection/01_04_select_images.py) | [Apply QC and pairing rules to classify IDA images for download or review.](../docs/01_05_code_relationships.md#script-01-04) |
| 🟡 | [01_05_selection_identity.py](image_selection/01_05_selection_identity.py) | [Normalize image IDs and acquisition dates across source tables.](../docs/01_05_code_relationships.md#script-01-05) |
| 🟡 | [01_06_series_evidence.py](image_selection/01_06_series_evidence.py) | [Identify resting BOLD and T1w series and flag conflicting scanner metadata.](../docs/01_05_code_relationships.md#script-01-06) |
| 🟡 | [01_07_pair_scans.py](image_selection/01_07_pair_scans.py) | [Propose T1w references for each EPI scan using acquisition dates and source QC.](../docs/01_05_code_relationships.md#script-01-07) |
| 🟡 | [01_08_reconcile.py](image_selection/01_08_reconcile.py) | [Compare legacy image lists with the current IDA inventory when requested.](../docs/01_05_code_relationships.md#script-01-08) |
