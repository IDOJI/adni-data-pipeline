# Resting-state fMRI

<a id="setup"></a>[Set up your study folder](support/docs/00_04_setup.md). Run the commands from this directory. Stop after 03 for native fMRIPrep outputs or continue from 04 with the same study.

<a id="select"></a><a id="convert"></a><a id="process"></a><a id="harmonize"></a><a id="structure"></a><a id="steps-and-commands"></a>

| Stage | Task | Output |
|---|---|---|
| [01 · Choose scans](01-selection/docs/01_00_select_scans.md) | Pair resting BOLD and T1w images by identity, source QC and acquisition date. | Download list and reviewed EPI–T1 pairs |
| [02 · Prepare BIDS](02-bids/docs/02_00_prepare_bids.md) | Convert the downloads and verify the selected pairs. | BIDS images and binding receipt |
| [03 · Preprocess with fMRIPrep](03-preprocessing/docs/03_00_preprocess.md) | Run MRIQC and fMRIPrep on verified pairs. | Preprocessed images, confounds and reports |
| [04 · Postprocess with XCP-D](04-postprocessing/docs/04_00_postprocess.md) | Denoise each eligible run and calculate connectivity. | Retained BOLD, regional measures and FC |
| [05 · Export analysis data](05-export/docs/05_00_export.md) | Extract tables and labelled matrices. | Data frames and ROI × ROI Pearson FC |
| [06 · Review the cohort](06-quality-control/docs/06_00_review_cohort.md) | Review imaging quality and clinical eligibility. | Included, excluded and held scans |
| [07 · Adjust for scanner differences](07-harmonization/docs/07_00_harmonize.md) | Audit scanner groups and fit ComBat. | Original and adjusted connectivity |

[Methods](support/docs/00_01_protocol_index.md) · [Public example](support/reproducibility/00_07_run_examples.md) · [Validation](support/docs/00_10_validation.md) · [Support](support/README.md)
