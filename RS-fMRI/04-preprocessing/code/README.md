| Origin<br>🟢 statMIND<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [03_00_preprocess.py](03_00_preprocess.py) | **Default** · entry point | [Run MRIQC and fMRIPrep on verified BOLD–T1w pairs.](../docs/03_12_script_reference.md#script-03-00) |
| 🟡 | [03_01_imaging.py](sessionwise_preprocessing/03_01_imaging.py) | **Default** | [Dispatch stage commands and schedule eligible pairs.](../docs/03_12_script_reference.md#script-03-01) |
| 🟡 | [03_02_make_source_manifest.py](sessionwise_preprocessing/03_02_make_source_manifest.py) | **Default** | [Check the session’s T1w and BOLD inputs and record their hashes.](../docs/03_12_script_reference.md#script-03-02) |
| 🟡 | [03_03_run_seeded_session.py](sessionwise_preprocessing/03_03_run_seeded_session.py) | **Default** | [Run sessionwise preprocessing with fixed random seeds.](../docs/03_12_script_reference.md#script-03-03) |
| 🟡 | [03_04_run_session.py](sessionwise_preprocessing/03_04_run_session.py) | **Default** | [Build and execute MRIQC and fMRIPrep container commands.](../docs/03_12_script_reference.md#script-03-04) |
| 🟡 | [03_06_publish_pairs.py](sessionwise_preprocessing/03_06_publish_pairs.py) | **Default** | [Publish verified derivatives by participant and acquisition-date pair.](../docs/03_12_script_reference.md#script-03-06) |
| 🟢 | [03_09_mriqc_outliers.R](diagnostics/03_09_mriqc_outliers.R) | **Default** · stage 06 IQMs | [Flag session-level outliers in cohort MRIQC metrics.](../docs/03_12_script_reference.md#script-03-09) |
| 🟡 | [03_05_observe_session.py](sessionwise_preprocessing/03_05_observe_session.py) | As needed · Session recovery | [Recover logs and exit status when the host runner loses a container.](../docs/03_12_script_reference.md#script-03-05) |
| 🟢 | [03_07_mriqc_participant.slurm](slurm/03_07_mriqc_participant.slurm) | As needed · Slurm | [Generate participant-level MRIQC job arrays for Slurm.](../docs/03_12_script_reference.md#script-03-07) |
| 🟢 | [03_08_mriqc_group.slurm](slurm/03_08_mriqc_group.slurm) | As needed · Slurm | [Build the MRIQC group report from participant results.](../docs/03_12_script_reference.md#script-03-08) |
| 🟢 | [03_10_make_bids_filters.py](slurm/03_10_make_bids_filters.py) | As needed · Slurm | [Write per-participant BIDS filters for the selected sessions.](../docs/03_12_script_reference.md#script-03-10) |
| 🟢 | [03_11_run_fmriprep_bids_filter_array_all.sh](slurm/03_11_run_fmriprep_bids_filter_array_all.sh) | As needed · Slurm | [Generate fMRIPrep Slurm job arrays for the filtered sessions.](../docs/03_12_script_reference.md#script-03-11) |
| 🟢 | [03_12_fmriprep_error_report.py](diagnostics/03_12_fmriprep_error_report.py) | As needed · Slurm | [Classify fMRIPrep failures from Slurm logs and crash files.](../docs/03_12_script_reference.md#script-03-12) |
| 🟢 | [03_13_rerun_fmriprep_bold_create_job_array.sh](slurm/03_13_rerun_fmriprep_bold_create_job_array.sh) | As needed · Slurm | [List participants with BOLD inputs and missing preprocessed BOLD for retry.](../docs/03_12_script_reference.md#script-03-13) |
| 🟢 | [03_14_fmriprep_rerun_synflag_array.slurm](slurm/03_14_fmriprep_rerun_synflag_array.slurm) | As needed · Slurm | [Retry fMRIPrep with SyN correction when phase-encoding metadata permit it.](../docs/03_12_script_reference.md#script-03-14) |
| 🟢 | [03_15_fmriprep_rerun_nosynflag_array.slurm](slurm/03_15_fmriprep_rerun_nosynflag_array.slurm) | As needed · Slurm | [Retry fMRIPrep without SyN distortion correction.](../docs/03_12_script_reference.md#script-03-15) |
| 🟡 | [03_16_activate_when_idle.py](diagnostics/03_16_activate_when_idle.py) | As needed · ANTs logging | [Enable registration logging after active workers finish.](../docs/03_12_script_reference.md#script-03-16) |
| 🟡 | [03_17_log_registration.py](diagnostics/03_17_log_registration.py) | As needed · ANTs logging | [Run preprocessing with verbose registration logging.](../docs/03_12_script_reference.md#script-03-17) |
| 🟡 | [03_18_ants_registration](diagnostics/03_18_ants_registration) | As needed · ANTs logging | [Capture verbose output from the ANTs registration executable.](../docs/03_12_script_reference.md#script-03-18) |
| 🟡 | [03_19_export_processing_times.py](diagnostics/03_19_export_processing_times.py) | As needed · Timing reports | [Export per-stage and total processing times.](../docs/03_12_script_reference.md#script-03-19) |
| 🟡 | [03_20_seeded_volume_workflow.py](volume_workflow/03_20_seeded_volume_workflow.py) | As needed · Volume-only profile | [Run the volume-only profile with fixed random seeds.](../docs/03_12_script_reference.md#script-03-20) |
| 🟡 | [03_21_volume_workflow.py](volume_workflow/03_21_volume_workflow.py) | As needed · Volume-only profile | [Build, run and verify volume-only container jobs.](../docs/03_12_script_reference.md#script-03-21) |
| 🟡 | [03_22_qc_images.py](volume_workflow/03_22_qc_images.py) | As needed · Volume-only profile | [Measure voxel values and render QC mosaics.](../docs/03_12_script_reference.md#script-03-22) |
| 🟡 | [03_23_audit_outputs.py](volume_workflow/03_23_audit_outputs.py) | As needed · Volume-only profile | [Audit the completeness and consistency of volume outputs.](../docs/03_12_script_reference.md#script-03-23) |
| 🟡 | [03_24_repair_xcpd_metadata.py](volume_workflow/03_24_repair_xcpd_metadata.py) | As needed · Volume-only profile | [Restore missing spatial and temporal units in smoothed NIfTI headers.](../docs/03_12_script_reference.md#script-03-24) |

| Settings and dependencies | Use | Role |
|---|---|---|
| [local_batch.seeded.example.json](sessionwise_preprocessing/local_batch.seeded.example.json) | **Default** | Seeded session defaults and pinned images. |
| [local_batch.example.json](sessionwise_preprocessing/local_batch.example.json) | As needed | Local batch template. |
| [config.seeded.example.json](volume_workflow/config.seeded.example.json) · [config.example.json](volume_workflow/config.example.json) | As needed | Volume-only templates. |
