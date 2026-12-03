# 🟥 ADNI Data Pipeline

[Set up your RS-fMRI study](RS-fMRI/support/docs/00_04_setup.md). Use stages 01–03 for preprocessing. Continue from 04 when you need denoised time series and functional connectivity.

## 🟩 RS-fMRI stages

| Stage | Task | Output |
|---|---|---|
| [01 · Select resting-state fMRI and T1-weighted scans](RS-fMRI/01-selection/README.md) | Pair resting BOLD and T1w images by identity, source QC and acquisition date. | Download list and reviewed EPI–T1 pairs |
| [02 · Convert DICOM scans to BIDS](RS-fMRI/02-bids/README.md) | Convert selected DICOMs into participant folders, organize the images as BIDS and verify the pairs. | `Original/` NIfTI/JSON pairs, BIDS images and binding receipt |
| [03 · Preprocess fMRI with fMRIPrep](RS-fMRI/03-preprocessing/README.md) | Run MRIQC and fMRIPrep on verified pairs. | Preprocessed images, confounds and reports |
| [04 · Denoise fMRI and compute connectivity with XCP-D](RS-fMRI/04-postprocessing/README.md) | Run XCP-D to denoise each eligible run and calculate connectivity. | Retained BOLD, regional measures and FC |
| [05 · Export analysis tables and connectivity matrices](RS-fMRI/05-export/README.md) | Extract tables and labelled matrices. | Data frames and ROI × ROI Pearson FC |
| [06 · Review scan quality and clinical eligibility](RS-fMRI/06-quality-control/README.md) | Review imaging quality and clinical eligibility. | Included, excluded and held scans |
| [07 · Harmonize connectivity across scanners with ComBat](RS-fMRI/07-harmonization/README.md) | Audit scanner groups and fit ComBat. | Original and adjusted connectivity |

[Genetic data (SNP)](SNP/README.md) · [Public example](RS-fMRI/support/reproducibility/00_07_run_examples.md) · [Methods](RS-fMRI/support/docs/00_01_protocol_index.md) · [Credits](RS-fMRI/support/NOTICE.md) · [Citation](RS-fMRI/support/pipeline/CITATION.cff) · [License](LICENSE)
