# 🟥 Scan selection code relationships

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project · Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

## 🟩 Scan selection

On a rerun, the entry point can verify an existing selection receipt with [02_20](../../02-bids/code/bids_identity/02_20_bind_images.py).

| Script | Role | Output |
|---|---|---|
| <a id="script-01-00"></a>[01_00](../code/01_00_select_scans.py) | Run source QC and scan selection to produce the IDA download list. | Download IDs and reviewed pairs |
| <a id="script-01-01"></a>[01_01](../code/source_qc/01_01_audit_source_qc.py) | Audit ADNI quality grades and scan deletion records before selection. | Source-QC bundle |
| <a id="script-01-02"></a>[01_02](../code/source_qc/01_02_qc_registry.py) | Match source quality and deletion records to individual scans. | Scan-level QC matches |
| <a id="script-01-03"></a>[01_03](../code/source_qc/01_03_nfq_quality.py) | Match NFQ quality grades to BOLD scans and flag ambiguous matches. | Linked radiology grades |
| <a id="script-01-04"></a>[01_04](../code/image_selection/01_04_select_images.py) | Apply QC and pairing rules to classify IDA images for download or review. | Selection manifest |
| <a id="script-01-05"></a>[01_05](../code/image_selection/01_05_selection_identity.py) | Normalize image IDs and acquisition dates across source tables. | Normalized keys |
| <a id="script-01-06"></a>[01_06](../code/image_selection/01_06_series_evidence.py) | Identify resting BOLD and T1w series and flag conflicting scanner metadata. | Series classes and scanner conflicts |
| <a id="script-01-07"></a>[01_07](../code/image_selection/01_07_pair_scans.py) | Propose T1w references for each EPI scan using acquisition dates and source QC. | Dated EPI–T1 pairs |
| <a id="script-01-08"></a>[01_08](../code/image_selection/01_08_reconcile.py) | Compare legacy image lists with the current IDA inventory when requested. | Reconciliation report |

[![01_00 calls source QC, then image selection. Optional legacy reconciliation reads the selection files and shares the identity helpers.](../../../.github/diagrams/01_00_code_selection.png)](../../../.github/diagrams/01_00_code_selection.png)

[Mermaid source](../../../.github/diagrams/01_00_code_selection.mmd)

[Code index](../code/README.md) · [Run scan selection](../README.md#select-image-ids) · [Script inputs and outputs](01_00_select_scans.md)
