# Choosing an fMRIPrep profile

Choose a profile by output and input layout. [Step 4A verified pairs](../../a-preparation/docs/02_08_verify_image_pairs.md) use the sessionwise profile.

| Need | Workflow | Where to look |
|---|---|---|
| Standard verified study, FreeSurfer surfaces and 91k CIFTI | [Run Step 4B](../README.md#run) | `Step04B_preprocessing-fMRIPrep/<PTID>/sessions/<pair>/fmriprep/` |
| One verified pair with manual checks | [MRIQC](03_02_measure_image_quality.md) then [sessionwise fMRIPrep](03_04_process_sessionwise.md#what-the-fmriprep-options-do) | `$CASE/derivatives/fmriprep/` |
| Registration iterations for a manual run | [Launch fMRIPrep with ANTs logging](03_05_log_ants_iterations.md) | Same derivatives plus attempt logs |
| One BIDS session with volume-only outputs and aCompCor | [Volume workflow](03_06_run_volume_profile.md#what-the-volume-fmriprep-options-do) | Configured `fmriprep_output` and `xcpd_output` |

## Interpret the outputs

Both [seeded profiles](03_01_fixed_seed_settings.md) use fMRIPrep 25.2.7 for spatial alignment, motion and distortion correction, and confounds. XCP-D models noise and censors time points by framewise displacement.

[Esteban et al. (2019)](https://doi.org/10.1038/s41592-018-0235-4) describe the method. The [evidence review](../../../support/docs/00_09_stage_evidence.md#stage-7) distinguishes project settings from published methods. Review the images before deciding on inclusion.
