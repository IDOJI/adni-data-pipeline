# 🟥 03 · Preprocessing code

<a id="03--code"></a><a id="session-runner"></a>

## 🟩 Code by task

[Sessionwise preprocessing](sessionwise_preprocessing/) is the default. [Slurm jobs](slurm/), [diagnostics](diagnostics/) and the [volume-only workflow](volume_workflow/) are optional.

## 🟩 Code relationships

Solid arrows show calls and code dependencies. Dotted arrows show files or configuration passed between tools. Script numbers match the table below.

### 🟨 Default session workflow

[![03_00 starts the dispatcher. The shared coordinator schedules verified pairs, runs MRIQC and fMRIPrep through the seeded session runner, and calls the publisher.](../../../.github/diagrams/03_00_code_session.png)](../../../.github/diagrams/03_00_code_session.png)

[Mermaid source](../../../.github/diagrams/03_00_code_session.mmd) · [Shared coordinator](../../support/start/support/imaging.py) · [Pair preparation](../../02-bids/code/README.md#stage-03-pair-preparation)

### 🟨 Optional Slurm jobs

[![MRIQC group reports consume participant results. fMRIPrep jobs use BIDS filters, and their failure reports guide retries.](../../../.github/diagrams/03_00_code_slurm.png)](../../../.github/diagrams/03_00_code_slurm.png)

Submit the generated arrays separately and split retry candidates by SyN eligibility. Stage 06 also calls 03_09 for cohort MRIQC flags. [Mermaid source](../../../.github/diagrams/03_00_code_slurm.mmd)

### 🟨 Optional session tools

[![Session tools log registration, recover interrupted jobs and summarize timing.](../../../.github/diagrams/03_00_code_tools.png)](../../../.github/diagrams/03_00_code_tools.png)

[Mermaid source](../../../.github/diagrams/03_00_code_tools.mmd)

### 🟨 Optional volume workflow

[![The seeded volume runner produces derivatives for QC mosaics, header repair and output audits.](../../../.github/diagrams/03_00_code_volume.png)](../../../.github/diagrams/03_00_code_volume.png)

[Mermaid source](../../../.github/diagrams/03_00_code_volume.mmd)

## 🟩 Scripts

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project

| Origin | Script | Role |
|:---:|---|---|
| 🟡 | [03_00_preprocess.py](03_00_preprocess.py) | Run MRIQC and fMRIPrep on verified BOLD–T1w pairs. |
| 🟡 | [03_01_imaging.py](sessionwise_preprocessing/03_01_imaging.py) | Dispatch stage commands and schedule eligible pairs. |
| 🟡 | [03_02_make_source_manifest.py](sessionwise_preprocessing/03_02_make_source_manifest.py) | Check the session’s T1w and BOLD inputs and record their hashes. |
| 🟡 | [03_03_run_seeded_session.py](sessionwise_preprocessing/03_03_run_seeded_session.py) | Run sessionwise preprocessing with fixed random seeds. |
| 🟡 | [03_04_run_session.py](sessionwise_preprocessing/03_04_run_session.py) | Build and execute MRIQC and fMRIPrep container commands. |
| 🟡 | [03_05_observe_session.py](sessionwise_preprocessing/03_05_observe_session.py) | Recover logs and exit status when the host runner loses a container. |
| 🟡 | [03_06_publish_pairs.py](sessionwise_preprocessing/03_06_publish_pairs.py) | Publish verified derivatives by participant and acquisition-date pair. |
| 🟢 | [03_07_mriqc_participant.slurm](slurm/03_07_mriqc_participant.slurm) | Generate participant-level MRIQC job arrays for Slurm. |
| 🟢 | [03_08_mriqc_group.slurm](slurm/03_08_mriqc_group.slurm) | Build the MRIQC group report from participant results. |
| 🟢 | [03_09_mriqc_outliers.R](diagnostics/03_09_mriqc_outliers.R) | Flag session-level outliers in cohort MRIQC metrics. |
| 🟢 | [03_10_make_bids_filters.py](slurm/03_10_make_bids_filters.py) | Write per-participant BIDS filters for the selected sessions. |
| 🟢 | [03_11_run_fmriprep_bids_filter_array_all.sh](slurm/03_11_run_fmriprep_bids_filter_array_all.sh) | Generate fMRIPrep Slurm job arrays for the filtered sessions. |
| 🟢 | [03_12_fmriprep_error_report.py](diagnostics/03_12_fmriprep_error_report.py) | Classify fMRIPrep failures from Slurm logs and crash files. |
| 🟢 | [03_13_rerun_fmriprep_bold_create_job_array.sh](slurm/03_13_rerun_fmriprep_bold_create_job_array.sh) | List participants with BOLD inputs and missing preprocessed BOLD for retry. |
| 🟢 | [03_14_fmriprep_rerun_synflag_array.slurm](slurm/03_14_fmriprep_rerun_synflag_array.slurm) | Retry fMRIPrep with SyN correction when phase-encoding metadata permit it. |
| 🟢 | [03_15_fmriprep_rerun_nosynflag_array.slurm](slurm/03_15_fmriprep_rerun_nosynflag_array.slurm) | Retry fMRIPrep without SyN distortion correction. |
| 🟡 | [03_16_activate_when_idle.py](diagnostics/03_16_activate_when_idle.py) | Enable registration logging after active workers finish. |
| 🟡 | [03_17_log_registration.py](diagnostics/03_17_log_registration.py) | Run preprocessing with verbose registration logging. |
| 🟡 | [03_18_ants_registration](diagnostics/03_18_ants_registration) | Capture verbose output from the ANTs registration executable. |
| 🟡 | [03_19_export_processing_times.py](diagnostics/03_19_export_processing_times.py) | Export per-stage and total processing times. |
| 🟡 | [03_20_seeded_volume_workflow.py](volume_workflow/03_20_seeded_volume_workflow.py) | Run the volume-only profile with fixed random seeds. |
| 🟡 | [03_21_volume_workflow.py](volume_workflow/03_21_volume_workflow.py) | Build, run and verify volume-only container jobs. |
| 🟡 | [03_22_qc_images.py](volume_workflow/03_22_qc_images.py) | Measure voxel values and render QC mosaics. |
| 🟡 | [03_23_audit_outputs.py](volume_workflow/03_23_audit_outputs.py) | Audit the completeness and consistency of volume outputs. |
| 🟡 | [03_24_repair_xcpd_metadata.py](volume_workflow/03_24_repair_xcpd_metadata.py) | Restore missing spatial and temporal units in smoothed NIfTI headers. |

[Run preprocessing](../README.md#run-preprocessing) · [Script origins](../README.md#scripts-and-source) · [Script inputs and outputs](../docs/03_12_script_reference.md)
