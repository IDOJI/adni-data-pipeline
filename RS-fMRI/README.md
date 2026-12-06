# 🟥 Resting-state fMRI and T1w

## 🟩 Start a study

[Install the software](support/docs/00_03_installation.md) and [set up a private study folder](support/docs/00_04_setup.md). Start at 01 to select the EPI–T1 pairs and generate their Image ID mapping. With previously converted NIfTI/JSON files, pass the directory containing the participant folders directly to stage 02, for example `convert "/path/to/images"`. For fMRIPrep derivatives, run through 03. Stage 04 is a separate XCP-D command.

Set `REPO` to your local checkout and pass the same `ADNI_WORK_DIR` to every stage. Stage 02 builds BIDS at `ADNI_WORK_DIR/bids/`. Stage 03 locates it there, and stages 04–07 use the records and outputs from the same study folder.

Open `ADNI_WORK_DIR/metadata/pipeline_errors.xlsx` to review errors and held or skipped acquisitions from the stage commands. Each run appends its own entries. [Error workbook](support/docs/00_04_setup.md#error-workbook)

<a id="select"></a><a id="convert"></a><a id="process"></a><a id="harmonize"></a><a id="structure"></a><a id="steps-and-commands"></a>

## 🟩 Pipeline stages

| Stage | Input | Results |
|---|---|---|
| [01 · Select BOLD and T1w scans](01-selection/README.md) | ADNI collections and QC tables | Approved pair list, session mapping and IDA download IDs |
| [02 · Convert DICOM to BIDS](02-bids/README.md) | DICOM or participant NIfTI/JSON pairs | BIDS dataset and binding receipt |
| [03 · Preprocess with fMRIPrep](03-preprocessing/README.md) | Verified BIDS pairs | MRIQC, fMRIPrep and confounds |
| [04 · Denoise and compute connectivity with XCP-D](04-postprocessing/README.md) | Completed fMRIPrep derivatives | Denoised BOLD, regional measures and FC |
| [05 · Export analysis tables and FC matrices](05-export/README.md) | Completed XCP-D runs | Tables and labelled FC matrices |
| [06 · Review imaging and clinical eligibility](06-quality-control/README.md) | Imaging QC, visual review and clinical tables | Imaging QC and inclusion audit |
| [07 · Harmonize connectivity with ComBat](07-harmonization/README.md) | Reviewed cohort, FC and scanner labels | Scanner audit and original/adjusted FC |

## 🟩 Find files

| Location | What to open |
|---|---|
| Each stage’s `README.md` | Inputs, commands and output locations |
| Each stage’s `code/` | Numbered scripts, example settings and the script index |
| Each stage’s `docs/` | Numbered guides, layouts and methods |
| [`support/`](support/README.md) | Shared installation, batch tools, tests and source records |

[Study folder by stage](support/docs/00_18_study_folder_by_stage.md) · [Public example](support/reproducibility/00_07_run_examples.md) · [Methods](support/docs/00_01_protocol_index.md) · [Validation](support/docs/00_10_validation.md)
