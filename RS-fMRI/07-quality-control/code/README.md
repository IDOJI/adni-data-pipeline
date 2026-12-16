| Origin<br>🟢 statMIND<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [06_00_review_cohort.py](06_00_review_cohort.py) | **Default** · entry point | [Compute MRIQC flags, preview or finalize imaging review, or check clinical eligibility.](../docs/06_00_review_cohort.md#script-06-00) |
| 🟢 | [06_02_summarize_motion_from_confounds.py](06_02_summarize_motion_from_confounds.py) | **Default** · Step 5 | [Summarize framewise displacement for each fMRIPrep run.](../docs/06_00_review_cohort.md#script-06-02) |
| 🟢 | [06_03_extract_euler_from_freesurfer.py](06_03_extract_euler_from_freesurfer.py) | **Default** · Step 5 | [Extract a FreeSurfer Euler number for each hemisphere.](../docs/06_00_review_cohort.md#script-06-03) |
| 🟢 | [06_04_finalize_inclusion.py](06_04_finalize_inclusion.py) | **Default** · Steps 5 and 7 | [Combine motion, Euler numbers and MRIQC flags into session inclusion decisions.](../docs/06_00_review_cohort.md#script-06-04) |
| 🟡 | [06_06_validate_clinical.py](06_06_validate_clinical.py) | **Default** | [Match included scans to clinical assessments by participant and date.](../docs/06_00_review_cohort.md#script-06-06) |
| 🟡 | [06_07_validate_inclusion.py](06_07_validate_inclusion.py) | **Default** | [Audit eligibility using source QC, clinical matches and confirmed exclusions.](../docs/06_00_review_cohort.md#script-06-07) |
| 🟡 | [06_01_motion_duration.py](06_01_motion_duration.py) | As needed · Standalone motion QC | [Calculate usable scan duration and frame masks from motion confounds.](../docs/06_00_review_cohort.md#script-06-01) |
| 🟢 | [06_05_build_imaging_input.py](06_05_build_imaging_input.py) | As needed · Standalone clinical linkage | [Add participant IDs, scan dates and nearest diagnoses to included sessions.](../docs/06_00_review_cohort.md#script-06-05) |
| 🟢 | [06_08_collect_sample_sizes.py](06_08_collect_sample_sizes.py) | As needed · Cohort counts | [Count participants and sessions retained at each pipeline stage.](../docs/06_00_review_cohort.md#script-06-08) |
| 🟢 | [06_09_make_sample_size_table.py](06_09_make_sample_size_table.py) | As needed · Cohort counts | [Tabulate participants and sessions retained or dropped at each stage.](../docs/06_00_review_cohort.md#script-06-09) |
| 🟢 | [06_10_plot_clinical_visits.py](06_10_plot_clinical_visits.py) | As needed · [Clinical visit plots](../../support/docs/00_03_installation.md#stage-software) | [Plot imaging dates and matched clinical visits on participant timelines.](../docs/06_00_review_cohort.md#script-06-10) |
