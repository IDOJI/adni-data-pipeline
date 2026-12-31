# 🟥 Step 7 · Scripts

## 🟩 Default

Start here when the Step 5 results for a single study or the merged Step 6 cohort are ready for review.

| Script | Description |
|---|---|
| [06_00_review_cohort.py](06_00_review_cohort.py) | Run `iqms` for the full cohort, `preview` for each review cycle, `finalize` for imaging decisions and `clinical` for eligibility. |

## 🟩 Cohort review and eligibility

Step 7 calls these helpers to flag unusual scans and check which sessions can enter the analysis.

| Script | Description |
|---|---|
| [_06_11_cohort_review.py](_06_11_cohort_review.py) | Report BOLD–T1w date differences and combine cohort flags with visual review decisions. |
| [06_08_mriqc_outliers.R](06_08_mriqc_outliers.R) | Flag session-level outliers in MRIQC measures across the cohort. [statMIND](../docs/06_00_review_cohort.md#code-relationships) |
| [_06_06_validate_clinical.py](_06_06_validate_clinical.py) | Match included scans to clinical assessments by participant and date. |
| [_06_07_validate_inclusion.py](_06_07_validate_inclusion.py) | Audit inclusion decisions against source QC, clinical matches and confirmed exclusions. |

## 🟩 Optional imaging checks

Use these tools to investigate motion, surface quality or imaging decisions separately from the cohort review.

| Script | Description |
|---|---|
| [06_01_motion_duration.py](06_01_motion_duration.py) | Calculate retained scan duration and frame masks after motion censoring. |
| [_06_02_summarize_motion_from_confounds.py](_06_02_summarize_motion_from_confounds.py) | Summarize framewise displacement from fMRIPrep confounds for each run. [statMIND](../docs/06_00_review_cohort.md#code-relationships) |
| [_06_03_extract_euler_from_freesurfer.py](_06_03_extract_euler_from_freesurfer.py) | Extract a FreeSurfer Euler number for each hemisphere. [statMIND](../docs/06_00_review_cohort.md#code-relationships) |
| [_06_04_finalize_inclusion.py](_06_04_finalize_inclusion.py) | Combine motion, surface quality and MRIQC flags into session inclusion decisions. [statMIND](../docs/06_00_review_cohort.md#code-relationships) |

## 🟩 Optional clinical and cohort reports

Use these tools to review visit timing or report how the sample size changes across stages.

| Script | Description |
|---|---|
| [06_05_build_imaging_input.py](06_05_build_imaging_input.py) | Link visit labels to participant IDs, scan dates and the nearest diagnoses. [statMIND](../docs/06_00_review_cohort.md#code-relationships) |
| [_06_09_make_sample_size_table.py](_06_09_make_sample_size_table.py) | Tabulate the participants and sessions retained or excluded at each stage. [statMIND](../docs/06_00_review_cohort.md#code-relationships) |
| [06_10_plot_clinical_visits.py](06_10_plot_clinical_visits.py) | Plot scans and matched clinical visits on each participant’s timeline. [Visit guide](../docs/06_03_link_clinical_scores.md) [statMIND](../docs/06_00_review_cohort.md#code-relationships) |

[Guides](../docs/README.md)
