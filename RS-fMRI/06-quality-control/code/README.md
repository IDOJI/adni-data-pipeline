# 🟥 06 · Cohort quality control code

[Run cohort quality control](../README.md#compute-cohort-mriqc-flags)

## 🟩 Scripts

| Script | Role |
|---|---|
| [06_00_review_cohort.py](06_00_review_cohort.py) | Run cohort MRIQC flagging, final imaging review or clinical eligibility checks. |
| [06_01_motion_duration.py](06_01_motion_duration.py) | Calculate usable scan duration and frame masks from motion confounds. |
| [06_02_summarize_motion_from_confounds.py](06_02_summarize_motion_from_confounds.py) | Summarize framewise displacement for each fMRIPrep run. |
| [06_03_extract_euler_from_freesurfer.py](06_03_extract_euler_from_freesurfer.py) | Extract a FreeSurfer Euler number for each hemisphere. |
| [06_04_finalize_inclusion.py](06_04_finalize_inclusion.py) | Combine motion, Euler numbers and MRIQC flags into session inclusion decisions. |
| [06_05_build_imaging_input.py](06_05_build_imaging_input.py) | Add participant IDs, scan dates and nearest diagnoses to included sessions. |
| [06_06_validate_clinical.py](06_06_validate_clinical.py) | Match included scans to clinical assessments by participant and date. |
| [06_07_validate_inclusion.py](06_07_validate_inclusion.py) | Audit eligibility using source QC, clinical matches and confirmed exclusions. |
| [06_08_collect_sample_sizes.py](06_08_collect_sample_sizes.py) | Count participants and sessions retained at each pipeline stage. |
| [06_09_make_sample_size_table.py](06_09_make_sample_size_table.py) | Tabulate participants and sessions retained or dropped at each stage. |
| [06_10_plot_clinical_visits.py](06_10_plot_clinical_visits.py) | Plot imaging dates and matched clinical visits on participant timelines. |
