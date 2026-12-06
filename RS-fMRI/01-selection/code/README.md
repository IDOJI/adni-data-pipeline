| Origin<br>🟡 First project version | Script | Use | Role |
|:---:|---|---|---|
| [🟡](https://github.com/IDOJI/adni-data-pipeline/blob/b295a87441287921859a52c0f76118f596901c62/RS-fMRI/start/01_select.py) | [01_00_select_scans.py](01_00_select_scans.py) | **Default** · entry point | [Run source QC and scan selection to produce the IDA download list.](../docs/01_00_select_scans.md#script-01-00) |
| [🟡](https://github.com/IDOJI/adni-data-pipeline/blob/827d826374dd1004761a796ba88b11d8f1259601/RS-fMRI/02_custom/s3a_source_qc/run.py) | [01_01_audit_source_qc.py](source_qc/01_01_audit_source_qc.py) | **Default** | [Audit ADNI quality grades and scan deletion records before selection.](../docs/01_00_select_scans.md#script-01-01) |
| [🟡](https://github.com/IDOJI/adni-data-pipeline/blob/827d826374dd1004761a796ba88b11d8f1259601/RS-fMRI/02_custom/s3a_source_qc/qc_registry.py) | [01_02_qc_registry.py](source_qc/01_02_qc_registry.py) | **Default** | [Match source quality and deletion records to individual scans.](../docs/01_00_select_scans.md#script-01-02) |
| [🟡](https://github.com/IDOJI/adni-data-pipeline/blob/827d826374dd1004761a796ba88b11d8f1259601/RS-fMRI/02_custom/s3a_source_qc/nfq_quality.py) | [01_03_nfq_quality.py](source_qc/01_03_nfq_quality.py) | **Default** | [Match NFQ quality grades to BOLD scans and flag ambiguous matches.](../docs/01_00_select_scans.md#script-01-03) |
| [🟡](https://github.com/IDOJI/adni-data-pipeline/blob/ecf87a0a8e091ba670ec923e557d04287d197144/RS-fMRI/pipeline/s3b_image_selection/run.py) | [01_04_select_images.py](image_selection/01_04_select_images.py) | **Default** | [Apply QC and pairing rules to classify IDA images for download or review.](../docs/01_00_select_scans.md#script-01-04) |
| [🟡](https://github.com/IDOJI/adni-data-pipeline/blob/45a10ea11365f8c44b3d17fe10cc6cf9c4352925/RS-fMRI/pipeline/s3b_image_selection/selection_identity.py) | [01_05_selection_identity.py](image_selection/01_05_selection_identity.py) | **Default** | [Normalize image IDs and acquisition dates across source tables.](../docs/01_00_select_scans.md#script-01-05) |
| [🟡](https://github.com/IDOJI/adni-data-pipeline/blob/4c32963857c989b95eb7ffce44ba60bcd5161efe/RS-fMRI/pipeline/s3b_image_selection/series_evidence.py) | [01_06_series_evidence.py](image_selection/01_06_series_evidence.py) | **Default** | [Identify resting BOLD and T1w series and flag conflicting scanner metadata.](../docs/01_00_select_scans.md#script-01-06) |
| [🟡](https://github.com/IDOJI/adni-data-pipeline/blob/ecf87a0a8e091ba670ec923e557d04287d197144/RS-fMRI/pipeline/s3b_image_selection/pairing.py) | [01_07_pair_scans.py](image_selection/01_07_pair_scans.py) | **Default** | [Propose T1w references for each EPI scan using acquisition dates and source QC.](../docs/01_00_select_scans.md#script-01-07) |
| [🟡](https://github.com/IDOJI/adni-data-pipeline/blob/4c32963857c989b95eb7ffce44ba60bcd5161efe/RS-fMRI/pipeline/s3b_image_selection/reconcile.py) | [01_08_reconcile.py](image_selection/01_08_reconcile.py) | As needed · Legacy list comparison | [Compare legacy image lists with the current IDA inventory when requested.](../docs/01_00_select_scans.md#script-01-08) |

| Settings and dependencies | Use | Role |
|---|---|---|
| [image_selection.example.json](image_selection.example.json) | As needed | Standalone selection with a private configuration. |

| Related statMIND protocol | Scope |
|---|---|
| [Build and download an image collection (archived copy)](https://github.com/PRAGYA-1998/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s2_download/README.md) | Manual scan selection in LONI IDA. |
