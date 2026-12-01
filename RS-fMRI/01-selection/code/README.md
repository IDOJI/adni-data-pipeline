# 🟥 01 · Scan selection code

[Run scan selection](../README.md#select-image-ids)

## 🟩 Code relationships

Solid arrows show code calls. Dotted arrows show files passed between scripts. On a rerun, the entry point can verify an existing selection receipt with [02_20](../../02-bids/code/bids_identity/02_20_bind_images.py).

[![01_00 calls source QC, then image selection. Optional legacy reconciliation reads the selection files and shares the identity helpers.](../../../.github/diagrams/01_00_code_selection.png)](../../../.github/diagrams/01_00_code_selection.png)

[Mermaid source](../../../.github/diagrams/01_00_code_selection.mmd)

## 🟩 Scripts

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project

| Origin | Script | Role |
|:---:|---|---|
| 🟡 | [01_00_select_scans.py](01_00_select_scans.py) | Run source QC and scan selection to produce the IDA download list. |
| 🟡 | [01_01_audit_source_qc.py](source_qc/01_01_audit_source_qc.py) | Audit ADNI quality grades and scan deletion records before selection. |
| 🟡 | [01_02_qc_registry.py](source_qc/01_02_qc_registry.py) | Match source quality and deletion records to individual scans. |
| 🟡 | [01_03_nfq_quality.py](source_qc/01_03_nfq_quality.py) | Match NFQ quality grades to BOLD scans and flag ambiguous matches. |
| 🟡 | [01_04_select_images.py](image_selection/01_04_select_images.py) | Apply QC and pairing rules to classify IDA images for download or review. |
| 🟡 | [01_05_selection_identity.py](image_selection/01_05_selection_identity.py) | Normalize image IDs and acquisition dates across source tables. |
| 🟡 | [01_06_series_evidence.py](image_selection/01_06_series_evidence.py) | Identify resting BOLD and T1w series and flag conflicting scanner metadata. |
| 🟡 | [01_07_pair_scans.py](image_selection/01_07_pair_scans.py) | Propose T1w references for each EPI scan using acquisition dates and source QC. |
| 🟡 | [01_08_reconcile.py](image_selection/01_08_reconcile.py) | Compare legacy image lists with the current IDA inventory when requested. |
