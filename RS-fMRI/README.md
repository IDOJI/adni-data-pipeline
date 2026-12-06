# 🟥 Resting-state fMRI and T1w

## 🟩 Start a study

[Install the software](support/docs/00_03_installation.md) and [set up a private study folder](support/docs/00_04_setup.md). Start at 01 to choose ADNI scans, or at 02 `convert` if you already have the participant NIfTI/JSON pairs in `Original/`. For fMRIPrep derivatives, run through 03. Stage 04 is a separate XCP-D command.

<a id="select"></a><a id="convert"></a><a id="process"></a><a id="harmonize"></a><a id="structure"></a><a id="steps-and-commands"></a>

## 🟩 Steps and commands

| Stage | Input | Run | Results |
|---|---|:---:|---|
| [01 · Select BOLD and T1w scans](01-selection/README.md) | [ADNI collections and QC tables](01-selection/README.md#input) | [Run](01-selection/README.md#run) | [Pair review and Image IDs](01-selection/README.md#results) |
| [02 · Convert DICOM to BIDS](02-bids/README.md) | [DICOM or participant NIfTI/JSON pairs](02-bids/README.md#input) | [Run](02-bids/README.md#run) | [BIDS dataset and binding receipt](02-bids/README.md#results) |
| [03 · Preprocess with fMRIPrep](03-preprocessing/README.md) | [Verified BIDS pairs](03-preprocessing/README.md#input) | [Run](03-preprocessing/README.md#run) | [MRIQC, fMRIPrep and confounds](03-preprocessing/README.md#results) |
| [04 · Denoise and compute connectivity with XCP-D](04-postprocessing/README.md) | [Completed fMRIPrep derivatives](04-postprocessing/README.md#input) | [Run](04-postprocessing/README.md#run) | [Denoised BOLD, regional measures and FC](04-postprocessing/README.md#results) |
| [05 · Export analysis tables and FC matrices](05-export/README.md) | [Completed XCP-D runs](05-export/README.md#input) | [Run](05-export/README.md#run) | [Tables and labelled FC matrices](05-export/README.md#results) |
| [06 · Review imaging and clinical eligibility](06-quality-control/README.md) | [Imaging QC, visual review and clinical tables](06-quality-control/README.md#input) | [Run](06-quality-control/README.md#run) | [Imaging QC and inclusion audit](06-quality-control/README.md#results) |
| [07 · Harmonize connectivity with ComBat](07-harmonization/README.md) | [Reviewed cohort, FC and scanner labels](07-harmonization/README.md#input) | [Run](07-harmonization/README.md#run) | [Scanner audit and original/adjusted FC](07-harmonization/README.md#results) |

## 🟩 Find files

| Location | What to open |
|---|---|
| Each stage’s `README.md` | Inputs, commands and output locations |
| Each stage’s `code/` | Numbered scripts, example settings and the script index |
| Each stage’s `docs/` | Numbered guides, layouts and methods |
| [`support/`](support/README.md) | Shared installation, batch tools, tests and source records |

[Study folder by stage](support/docs/00_18_study_folder_by_stage.md) · [Public example](support/reproducibility/00_07_run_examples.md) · [Methods](support/docs/00_01_protocol_index.md) · [Validation](support/docs/00_10_validation.md)
