# 🟥 Step 7 · Scripts

## 🟩 Default

Start here when the Step 5 results for a single study or the merged Step 6 cohort are ready for review.

| Script | Description |
|---|---|
| [06_00_review_cohort.py](06_00_review_cohort.py) | Run `iqms` once, repeat `preview` after each review, then use `finalize` for imaging decisions and `clinical` for eligibility. |

## 🟩 Optional imaging checks

Use these tools to inspect motion, surface quality or imaging decisions for a separate set of sessions.

| Script | Description |
|---|---|
| [06_01_motion_duration.py](optional/imaging/06_01_motion_duration.py) | Calculate retained scan duration and frame masks after motion censoring. |
| [06_02_summarize_motion_from_confounds.py](optional/imaging/06_02_summarize_motion_from_confounds.py) | Summarize framewise displacement from fMRIPrep confounds for each run. |
| [06_03_extract_euler_from_freesurfer.py](optional/imaging/06_03_extract_euler_from_freesurfer.py) | Extract a FreeSurfer Euler number for each hemisphere. |
| [06_04_finalize_inclusion.py](optional/imaging/06_04_finalize_inclusion.py) | Combine motion, surface quality and MRIQC flags into standalone imaging decisions. |

## 🟩 Optional clinical checks

Use these commands to review visit timing, check clinical matches or audit eligibility outside the cohort run.

| Script | Description |
|---|---|
| [06_05_build_imaging_input.py](optional/clinical_review/06_05_build_imaging_input.py) | Link visit labels to participant IDs, scan dates and the nearest diagnoses. |
| [06_06_validate_clinical.py](optional/clinical_review/06_06_validate_clinical.py) | Match included scans to clinical assessments by participant and date. |
| [06_07_validate_inclusion.py](optional/clinical_review/06_07_validate_inclusion.py) | Audit inclusion decisions against source QC, clinical matches and confirmed exclusions. |
| [06_10_plot_clinical_visits.py](optional/clinical_review/06_10_plot_clinical_visits.py) | Plot scans and matched clinical visits on each participant’s timeline. |

## 🟩 Optional cohort reports

Use this report when you have stage counts and need to show how the sample size changes across the pipeline.

| Script | Description |
|---|---|
| [06_09_make_sample_size_table.py](optional/cohort_reports/06_09_make_sample_size_table.py) | Tabulate the participants and sessions retained or excluded at each stage. |

[Internal files](internal/README.md) · [Guides](../docs/README.md) · [Code relationships and attribution](../docs/06_00_review_cohort.md#code-relationships)
