# 🟥 Resting-state fMRI and T1w

## 🟩 Start a study

[Install the software](support/docs/00_03_installation.md) and [set up a private study folder](support/docs/00_04_setup.md). Select the EPI–T1 pairs in Step 1. If your scans are already in participant NIfTI/JSON folders, go to Step 3 after selection. For fMRIPrep derivatives, run through Step 4.

Set `REPO` to your local checkout and pass the same `ADNI_WORK_DIR` to every step. Step 3 builds BIDS at `ADNI_WORK_DIR/bids/`, which Step 4 finds automatically.

Open `ADNI_WORK_DIR/metadata/pipeline_errors.xlsx` to review errors and held or skipped acquisitions from the stage commands. Each run appends its own entries. [Error workbook](support/docs/00_04_setup.md#error-workbook)

<a id="select"></a><a id="convert"></a><a id="process"></a><a id="harmonize"></a><a id="structure"></a><a id="steps-and-commands"></a>

## 🟩 Pipeline steps

| Step | Input | Results |
|---|---|---|
| [Step 1 · Select BOLD and T1w scans](01-selection/README.md) | ADNI collections and QC tables | Approved pair list, session mapping and IDA download IDs |
| [Step 2 · Convert DICOM scans to NIfTI](02-dicom-to-nifti/README.md) | Selected DICOM series | Participant `EPI/` and `T1/` folders with NIfTI and JSON files |
| [Step 3 · Convert NIfTI to BIDS](03-bids/README.md) | NIfTI/JSON from Step 2 or an existing archive, plus the Step 1 receipt and mapping | Image ID sessions, direction repair evidence and a binding receipt |
| [Step 4 · Preprocess with fMRIPrep](04-preprocessing/README.md) | Verified BIDS pairs | MRIQC, fMRIPrep and confounds |
| [Step 5 · Denoise and compute connectivity with XCP-D](05-postprocessing/README.md) | Completed fMRIPrep derivatives | Denoised BOLD, regional measures and FC |
| [Step 6 · Export analysis tables and FC matrices](06-export/README.md) | Completed XCP-D runs | Tables and labelled FC matrices |
| [Step 7 · Review imaging and clinical eligibility](07-quality-control/README.md) | Imaging QC, visual review and clinical tables | Imaging QC and inclusion audit |
| [Step 8 · Harmonize connectivity with ComBat](08-harmonization/README.md) | Reviewed cohort, FC and scanner labels | Scanner audit and original/adjusted FC |

## 🟩 Find files

| Location | What to open |
|---|---|
| Each stage’s `README.md` | Inputs, commands and output locations |
| Each stage’s `code/` | Numbered scripts, example settings and the script index |
| Each stage’s `docs/` | Numbered guides, layouts and methods |
| [`support/`](support/README.md) | Shared installation, batch tools, tests and source records |

[Study folder by stage](support/docs/00_18_study_folder_by_stage.md) · [Public example](support/reproducibility/00_07_run_examples.md) · [Methods](support/docs/00_01_protocol_index.md) · [Validation](support/docs/00_10_validation.md)
