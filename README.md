# ADNI Data Pipeline

[Set up your RS-fMRI study](RS-fMRI/support/docs/00_04_setup.md). Use stages 01–03 for preprocessing. Continue from 04 when you need denoised time series and functional connectivity.

| Stage | Task | Output |
|---|---|---|
| [01 · Choose scans](RS-fMRI/01-selection/docs/01_00_select_scans.md) | Pair resting BOLD and T1w images by identity, source QC and acquisition date. | Download list and reviewed EPI–T1 pairs |
| [02 · Prepare BIDS](RS-fMRI/02-bids/docs/02_00_prepare_bids.md) | Convert the downloads and verify the selected pairs. | BIDS images and binding receipt |
| [03 · Preprocess with fMRIPrep](RS-fMRI/03-preprocessing/docs/03_00_preprocess.md) | Run MRIQC and fMRIPrep on verified pairs. | Preprocessed images, confounds and reports |
| [04 · Postprocess with XCP-D](RS-fMRI/04-postprocessing/docs/04_00_postprocess.md) | Denoise each eligible run and calculate connectivity. | Retained BOLD, regional measures and FC |
| [05 · Export analysis data](RS-fMRI/05-export/docs/05_00_export.md) | Extract tables and labelled matrices. | Data frames and ROI × ROI Pearson FC |
| [06 · Review the cohort](RS-fMRI/06-quality-control/docs/06_00_review_cohort.md) | Review imaging quality and clinical eligibility. | Included, excluded and held scans |
| [07 · Adjust for scanner differences](RS-fMRI/07-harmonization/docs/07_00_harmonize.md) | Audit scanner groups and fit ComBat. | Original and adjusted connectivity |

[Genetic data (SNP)](SNP/README.md) · [Public example](RS-fMRI/support/reproducibility/00_07_run_examples.md) · [Methods](RS-fMRI/support/docs/00_01_protocol_index.md) · [Credits](RS-fMRI/support/NOTICE.md) · [Citation](RS-fMRI/support/pipeline/CITATION.cff) · [License](LICENSE)
