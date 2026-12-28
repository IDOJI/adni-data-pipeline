# Step 1 · Scripts

| Origin<br>🟡 First project version | Script | Use | Role |
|:---:|---|---|---|
| [🟡](https://github.com/IDOJI/adni-data-pipeline/blob/b295a87441287921859a52c0f76118f596901c62/RS-fMRI/start/01_select.py) | [01_00_select_scans.py](01_00_select_scans.py) | **Default** · entry point | [Run source QC and scan selection to produce the IDA download list.](#script-01-00) |
| [🟡](https://github.com/IDOJI/adni-data-pipeline/blob/827d826374dd1004761a796ba88b11d8f1259601/RS-fMRI/02_custom/s3a_source_qc/run.py) | [_01_01_audit_source_qc.py](source_qc/_01_01_audit_source_qc.py) | **Default** | [Audit ADNI quality grades and scan deletion records before selection.](#script-01-01) |
| [🟡](https://github.com/IDOJI/adni-data-pipeline/blob/827d826374dd1004761a796ba88b11d8f1259601/RS-fMRI/02_custom/s3a_source_qc/qc_registry.py) | [_01_02_qc_registry.py](source_qc/_01_02_qc_registry.py) | **Default** | [Match source quality and deletion records to individual scans.](#script-01-02) |
| [🟡](https://github.com/IDOJI/adni-data-pipeline/blob/827d826374dd1004761a796ba88b11d8f1259601/RS-fMRI/02_custom/s3a_source_qc/nfq_quality.py) | [_01_03_nfq_quality.py](source_qc/_01_03_nfq_quality.py) | **Default** | [Match NFQ quality grades to BOLD scans and flag ambiguous matches.](#script-01-03) |
| [🟡](https://github.com/IDOJI/adni-data-pipeline/blob/ecf87a0a8e091ba670ec923e557d04287d197144/RS-fMRI/pipeline/s3b_image_selection/run.py) | [_01_04_select_images.py](image_selection/_01_04_select_images.py) | **Default** | [Apply QC and pairing rules to classify IDA images for download or review.](#script-01-04) |
| [🟡](https://github.com/IDOJI/adni-data-pipeline/blob/45a10ea11365f8c44b3d17fe10cc6cf9c4352925/RS-fMRI/pipeline/s3b_image_selection/selection_identity.py) | [_01_05_selection_identity.py](image_selection/_01_05_selection_identity.py) | **Default** | [Normalize image IDs and acquisition dates across source tables.](#script-01-05) |
| [🟡](https://github.com/IDOJI/adni-data-pipeline/blob/4c32963857c989b95eb7ffce44ba60bcd5161efe/RS-fMRI/pipeline/s3b_image_selection/series_evidence.py) | [_01_06_series_evidence.py](image_selection/_01_06_series_evidence.py) | **Default** | [Identify resting BOLD and T1w series and flag conflicting scanner metadata.](#script-01-06) |
| [🟡](https://github.com/IDOJI/adni-data-pipeline/blob/ecf87a0a8e091ba670ec923e557d04287d197144/RS-fMRI/pipeline/s3b_image_selection/pairing.py) | [_01_07_pair_scans.py](image_selection/_01_07_pair_scans.py) | **Default** | [Propose T1w references for each EPI scan using acquisition dates and source QC.](#script-01-07) |

<a id="script-01-00"></a>

## [01_00_select_scans.py](01_00_select_scans.py)

Read both collections and the ADNI tables from the study folder. Run source QC before selecting pairs. On a rerun, verify the existing receipts.

<a id="script-01-01"></a>

## [_01_01_audit_source_qc.py](source_qc/_01_01_audit_source_qc.py)

Combine Mayo and NFQ evidence in `01-selection/source-qc/image_qc.tsv`. The accompanying `artifact.json` records the source and output hashes.

<a id="script-01-02"></a>

## [_01_02_qc_registry.py](source_qc/_01_02_qc_registry.py)

Use `MRIQC.csv` to identify each acquisition. Match Mayo grades and the optional scan exclusion list by Image ID. A listed ID blocks selection.

<a id="script-01-03"></a>

## [_01_03_nfq_quality.py](source_qc/_01_03_nfq_quality.py)

Match `OVERALLQC` to a BOLD scan by Image ID or series UID. Without either identifier, require a unique match on participant, date, series number and time.

<a id="script-01-04"></a>

## [_01_04_select_images.py](image_selection/_01_04_select_images.py)

Join the collections to the QC records. Write selected pairs, review files and unique download IDs. The receipt records the hashes of these outputs.

<a id="script-01-05"></a>

## [_01_05_selection_identity.py](image_selection/_01_05_selection_identity.py)

Normalize the Image IDs and acquisition dates. Use both IDs to name each BIDS session, such as `ses-EPII801T1I902`.

<a id="script-01-06"></a>

## [_01_06_series_evidence.py](image_selection/_01_06_series_evidence.py)

Compare IDA descriptions with the MRIQC series type. Require evidence of rest for BOLD and flag conflicting scanner details.

<a id="script-01-07"></a>

## [_01_07_pair_scans.py](image_selection/_01_07_pair_scans.py)

Rank each participant’s T1w candidates for each EPI. Prefer an eligible same-day scan. Hold ties and pairs with unresolved checks.
