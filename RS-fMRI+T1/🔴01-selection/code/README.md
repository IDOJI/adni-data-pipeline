# 🟥 Step 1 · Scripts

## 🟩 Default

Start here once the ADNI collections and quality tables are in place, before downloading any DICOMs.

| Script | Description |
|---|---|
| [01_00_select_scans.py](01_00_select_scans.py) | Run source QC and scan selection, write the IDA download list and verify existing receipts on a rerun. [First version](https://github.com/IDOJI/adni-data-pipeline/blob/b295a87441287921859a52c0f76118f596901c62/RS-fMRI/start/01_select.py) |

## 🟩 Source quality checks

Step 1 runs these checks automatically before selecting scans.

| Script | Description |
|---|---|
| [_01_01_audit_source_qc.py](source_qc/_01_01_audit_source_qc.py) | Combine Mayo and NFQ evidence in `source-qc/image_qc.tsv` and record the input and output hashes. [First version](https://github.com/IDOJI/adni-data-pipeline/blob/827d826374dd1004761a796ba88b11d8f1259601/RS-fMRI/02_custom/s3a_source_qc/run.py) |
| [_01_02_qc_registry.py](source_qc/_01_02_qc_registry.py) | Use `MRIQC.csv` to match scans to Mayo grades and the optional exclusion list by Image ID. [First version](https://github.com/IDOJI/adni-data-pipeline/blob/827d826374dd1004761a796ba88b11d8f1259601/RS-fMRI/02_custom/s3a_source_qc/qc_registry.py) |
| [_01_03_nfq_quality.py](source_qc/_01_03_nfq_quality.py) | Match NFQ grades to BOLD scans by Image ID, series UID or a unique set of acquisition details. [First version](https://github.com/IDOJI/adni-data-pipeline/blob/827d826374dd1004761a796ba88b11d8f1259601/RS-fMRI/02_custom/s3a_source_qc/nfq_quality.py) |

## 🟩 Scan selection and pairing

Check these rules when a scan is missing from the download list or a pair needs review.

| Script | Description |
|---|---|
| [_01_04_select_images.py](image_selection/_01_04_select_images.py) | Join the collections to QC records using [normalized Image IDs and dates](../../support/pipeline/_scan_contract.py) and write selected pairs and review files. [First version](https://github.com/IDOJI/adni-data-pipeline/blob/ecf87a0a8e091ba670ec923e557d04287d197144/RS-fMRI/pipeline/s3b_image_selection/run.py) |
| [_01_06_series_evidence.py](image_selection/_01_06_series_evidence.py) | Identify resting-state BOLD and T1w series and flag conflicting scanner details. [First version](https://github.com/IDOJI/adni-data-pipeline/blob/4c32963857c989b95eb7ffce44ba60bcd5161efe/RS-fMRI/pipeline/s3b_image_selection/series_evidence.py) |
| [_01_07_pair_scans.py](image_selection/_01_07_pair_scans.py) | Rank T1w candidates for each BOLD scan, prefer eligible same-day scans and hold unresolved ties. [First version](https://github.com/IDOJI/adni-data-pipeline/blob/ecf87a0a8e091ba670ec923e557d04287d197144/RS-fMRI/pipeline/s3b_image_selection/pairing.py) |

[Guides](../docs/README.md)
