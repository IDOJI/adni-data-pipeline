# 🟥 Resting-state fMRI

## 🟩 Setup

Each stage README sets the local repository and study paths before its run command. Stages 03 and 04 run separately on the same study. [Study folder layout](support/docs/00_04_setup.md)

<a id="select"></a><a id="convert"></a><a id="process"></a><a id="harmonize"></a><a id="structure"></a>

## 🟩 Steps and commands

| Stage | Task | Output |
|---|---|---|
| [01 · Select resting-state fMRI and T1-weighted scans](01-selection/README.md) | Pair resting BOLD and T1w images by identity, source QC and acquisition date. | Download list and reviewed EPI–T1 pairs |
| [02 · Convert DICOM scans to BIDS](02-bids/README.md) | Convert selected DICOMs into participant folders, organize the images as BIDS and verify the pairs. | `Original/` NIfTI/JSON pairs, BIDS images and binding receipt |
| [03 · Preprocess fMRI with fMRIPrep](03-preprocessing/README.md) | Run MRIQC and fMRIPrep on verified pairs. | Preprocessed images, confounds and reports |
| [04 · Denoise fMRI and compute connectivity with XCP-D](04-postprocessing/README.md) | Run XCP-D to denoise each eligible run and calculate connectivity. | Retained BOLD, regional measures and FC |
| [05 · Export analysis tables and connectivity matrices](05-export/README.md) | Extract tables and labelled matrices. | Data frames and ROI × ROI Pearson FC |
| [06 · Review scan quality and clinical eligibility](06-quality-control/README.md) | Review imaging quality and clinical eligibility. | Included, excluded and held scans |
| [07 · Harmonize connectivity across scanners with ComBat](07-harmonization/README.md) | Audit scanner groups and fit ComBat. | Original and adjusted connectivity |

[Methods](support/docs/00_01_protocol_index.md) · [Public example](support/reproducibility/00_07_run_examples.md) · [Validation](support/docs/00_10_validation.md) · [Support](support/README.md)
