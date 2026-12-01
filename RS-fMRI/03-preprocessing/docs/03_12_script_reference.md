# 03.12 · Preprocessing scripts

Preview concurrency with `--dry-run`, or cap it with `--max-cpus`, `--max-memory-gib` and `--max-jobs`. The scheduler records `validated_acquisitions_per_hour` in `$STUDY/03-imaging/resources/*-schedule.jsonl`.

<a id="script-origins"></a>

<!-- scripts -->
| Order | Code | Task | Input | Output | Source |
|---|---|---|---|---|---|
| 03.00 | [03_00_preprocess.py](../code/03_00_preprocess.py) | Run intake, MRIQC and fMRIPrep for verified pairs. | Binding and BIDS | Native derivatives and handoff | Project |
| 03.01 | [03_01_imaging.py](../code/03_01_imaging.py) | Dispatch imaging, export and review commands. | Study and action | Stage execution | Project |
| 03.02 | [03_02_make_source_manifest.py](../code/sessionwise_preprocessing/03_02_make_source_manifest.py) | Hash the session’s source files. | Source images and sidecars | File hashes | [Local import](../../support/config/imported_sources.json) |
| 03.03 | [03_03_run_seeded_session.py](../code/sessionwise_preprocessing/03_03_run_seeded_session.py) | Run the fixed-seed session workflow. | Session configuration | Seeded execution record | Project |
| 03.04 | [03_04_run_session.py](../code/sessionwise_preprocessing/03_04_run_session.py) | Build and execute MRIQC and fMRIPrep commands. | Isolated BIDS and filters | Images, confounds and IQMs | [Local import](../../support/config/imported_sources.json) |
| 03.05 | [03_05_observe_session.py](../code/sessionwise_preprocessing/03_05_observe_session.py) | Record the status of existing containers. | Running containers | Observation records | [Local import](../../support/config/imported_sources.json) |
| 03.06 | [03_06_publish_pairs.py](../code/sessionwise_preprocessing/03_06_publish_pairs.py) | Publish verified MRIQC and fMRIPrep derivatives. | Verified stage outputs | Published pair | [Local import](../../support/config/imported_sources.json) |
| 03.07 | [03_07_mriqc_participant.slurm](../code/statmind/03_07_mriqc_participant.slurm) | Run participant-level MRIQC on Slurm. | BIDS participant | Participant IQMs | [statMIND adapted](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s6_mriqc/adni_mriqc.slurm) |
| 03.08 | [03_08_mriqc_group.slurm](../code/statmind/03_08_mriqc_group.slurm) | Aggregate MRIQC reports on Slurm. | Participant IQMs | Group reports | [statMIND adapted](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s6_mriqc/mriqc_group.slurm) |
| 03.09 | [03_09_mriqc_outliers.R](../code/statmind/03_09_mriqc_outliers.R) | Fit cohort MRIQC outlier models. | Cohort IQMs | Outlier flags | [statMIND adapted](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s6_mriqc/adni_outlier_pipeline.R) |
| 03.10 | [03_10_make_bids_filters.py](../code/statmind/03_10_make_bids_filters.py) | Build participant and session BIDS filters. | BIDS session labels | BIDS filters | [statMIND adapted](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s7_fmriprep/make_bids_filters.py) |
| 03.11 | [03_11_run_fmriprep_bids_filter_array_all.sh](../code/statmind/03_11_run_fmriprep_bids_filter_array_all.sh) | Launch filtered fMRIPrep Slurm jobs. | Filters and BIDS | fMRIPrep array jobs | [statMIND adapted](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s7_fmriprep/run_fmriprep_bids_filter_array_all.sh) |
| 03.12 | [03_12_fmriprep_error_report.py](../code/statmind/03_12_fmriprep_error_report.py) | Summarize fMRIPrep errors by cause. | fMRIPrep logs | Error summary | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s7_fmriprep/fmriprep_error_report.py) |
| 03.13 | [03_13_rerun_fmriprep_bold_create_job_array.sh](../code/statmind/03_13_rerun_fmriprep_bold_create_job_array.sh) | Build a retry array for incomplete BOLD runs. | Incomplete runs | Retry array | [statMIND adapted](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s7_fmriprep/rerun_fmriprep_bold_create_job_array.sh) |
| 03.14 | [03_14_fmriprep_rerun_synflag_array.slurm](../code/statmind/03_14_fmriprep_rerun_synflag_array.slurm) | Retry the SyN-enabled Slurm profile. | Retry array and BIDS | SyN derivatives | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s7_fmriprep/fmriprep_rerun_synflag_array.slurm) |
| 03.15 | [03_15_fmriprep_rerun_nosynflag_array.slurm](../code/statmind/03_15_fmriprep_rerun_nosynflag_array.slurm) | Retry the Slurm profile without the SyN flag. | Retry array and BIDS | Alternative derivatives | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s7_fmriprep/fmriprep_rerun_nosynflag_array.slurm) |
| 03.16 | [03_16_activate_when_idle.py](../code/03_16_activate_when_idle.py) | Enable verbose registration logging when workers finish. | Worker state | Logging activation | Project |
| 03.17 | [03_17_log_registration.py](../code/03_17_log_registration.py) | Run preprocessing with registration logging. | Preprocessing command | Registration logs | Project |
| 03.18 | [03_18_ants_registration](../code/03_18_ants_registration) | Forward ANTs arguments and capture verbose output. | ANTs command arguments | Registration trace | Project |
| 03.19 | [03_19_export_processing_times.py](../code/03_19_export_processing_times.py) | Summarize stage durations from execution records. | Attempt records | Timing tables | Project |
| 03.20 | [03_20_seeded_volume_workflow.py](../code/volume_workflow/03_20_seeded_volume_workflow.py) | Run the fixed-seed volume workflow. | Volume configuration | Seeded volume derivatives | Project |
| 03.21 | [03_21_volume_workflow.py](../code/volume_workflow/03_21_volume_workflow.py) | Run the alternative volume-based pipeline. | Volume configuration | Volume derivatives | [Local import](../../support/config/imported_sources.json) |
| 03.22 | [03_22_qc_images.py](../code/volume_workflow/03_22_qc_images.py) | Check voxel values and render review images. | Volume derivatives | Review images and statistics | [Local import](../../support/config/imported_sources.json) |
| 03.23 | [03_23_audit_outputs.py](../code/volume_workflow/03_23_audit_outputs.py) | Verify volume-workflow outputs. | Volume output tree | Output audit | [Local import](../../support/config/imported_sources.json) |
| 03.24 | [03_24_repair_xcpd_metadata.py](../code/volume_workflow/03_24_repair_xcpd_metadata.py) | Repair known missing output metadata. | Selected derivative metadata | Repaired metadata | [Local import](../../support/config/imported_sources.json) |
<!-- /scripts -->
