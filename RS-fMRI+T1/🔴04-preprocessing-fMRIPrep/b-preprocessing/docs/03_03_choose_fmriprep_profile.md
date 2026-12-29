# Choosing an fMRIPrep profile

Use the **sessionwise profile** for the [Step 1 selection](../../../🔴01-selection/docs/01_03_pair_epi_t1w.md) and [Step 4A verified pairs](../../a-preparation/docs/02_08_verify_image_pairs.md). The volume-only pilot has a separate input layout, output space and denoising model.

| Need | Workflow | Where to look |
|---|---|---|
| Standard verified study, FreeSurfer surfaces and 91k CIFTI | [Run Step 4B](../README.md#run) | `Step04B/derivatives/fmriprep/` |
| One verified pair with manual checks | [MRIQC](03_02_measure_image_quality.md) then [sessionwise fMRIPrep](03_04_process_sessionwise.md#what-the-fmriprep-options-do) | `$CASE/derivatives/fmriprep/` |
| Registration iterations for a manual run | [Launch fMRIPrep with ANTs logging](03_05_log_ants_iterations.md) | Same derivatives plus attempt logs |
| One BIDS session with volume-only outputs and aCompCor | [Volume workflow](03_06_run_volume_profile.md#what-the-volume-fmriprep-options-do) | Configured `fmriprep_output` and `xcpd_output` |

## Interpret the outputs

Both [seeded profiles](03_01_fixed_seed_settings.md) use fMRIPrep 25.2.7. It prepares the anatomy, estimates motion, handles distortion correction and aligns functional images to the anatomical reference and standard space. It writes aligned BOLD and a confounds table. XCP-D uses selected confounds to model noise. Motion correction realigns volumes in space, while framewise displacement censoring removes selected time points.

[Esteban et al. (2019)](https://doi.org/10.1038/s41592-018-0235-4) describe the method. The [evidence review](../../../support/docs/00_09_stage_evidence.md#stage-7) distinguishes project settings from published methods. Review the images before deciding on inclusion.
