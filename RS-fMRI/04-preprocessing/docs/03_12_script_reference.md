# 03.12 · Preprocessing scripts

Use `--jobs N` to request a fixed number of concurrent preprocessing pairs from the first batch. The scheduler divides the configured CPU and memory budget across those pairs in a new study. A resumed study retains its saved per-pair allocation. Check the plan with `--dry-run`. Disk space, reserved resources, and any `--max-cpus` or `--max-memory-gib` caps still apply. Use `--max-jobs` for an upper bound in automatic mode.

The scheduler records `validated_acquisitions_per_hour` in `$ADNI_WORK_DIR/03-imaging/resources/*-schedule.jsonl`.

<a id="script-origins"></a>

## Scripts

<!-- scripts -->
| Order | Code | Task | Input | Output |
|---|---|---|---|---|
| 1 | <a id="script-03-00"></a>[03_00_preprocess.py](../code/03_00_preprocess.py) | Run MRIQC and fMRIPrep on verified BOLD–T1w pairs. | Binding and BIDS | Native derivatives and handoff |
| 2 | <a id="script-03-01"></a>[03_01_imaging.py](../code/sessionwise_preprocessing/03_01_imaging.py) | Dispatch stage commands and schedule eligible pairs. | Study and action | Stage execution |
| 3 | <a id="script-03-02"></a>[03_02_make_source_manifest.py](../code/sessionwise_preprocessing/03_02_make_source_manifest.py) | Check the session’s T1w and BOLD inputs and record their hashes. | Source images and sidecars | File hashes |
| 4 | <a id="script-03-03"></a>[03_03_run_seeded_session.py](../code/sessionwise_preprocessing/03_03_run_seeded_session.py) | Run sessionwise preprocessing with fixed random seeds. | Session configuration | Seeded execution record |
| 5 | <a id="script-03-04"></a>[03_04_run_session.py](../code/sessionwise_preprocessing/03_04_run_session.py) | Build and execute MRIQC and fMRIPrep container commands. | Isolated BIDS and filters | Images, confounds and IQMs |
| 6 | <a id="script-03-05"></a>[03_05_observe_session.py](../code/sessionwise_preprocessing/03_05_observe_session.py) | Recover logs and exit status when the host runner loses a container. | Running containers | Observation records |
| 7 | <a id="script-03-06"></a>[03_06_publish_pairs.py](../code/sessionwise_preprocessing/03_06_publish_pairs.py) | Publish verified derivatives by participant and acquisition-date pair. | Verified stage outputs | Published pair |
| 8 | <a id="script-03-07"></a>[03_07_mriqc_participant.slurm](../code/slurm/03_07_mriqc_participant.slurm) | Generate participant-level MRIQC job arrays for Slurm. | BIDS participant | Participant IQMs |
| 9 | <a id="script-03-08"></a>[03_08_mriqc_group.slurm](../code/slurm/03_08_mriqc_group.slurm) | Build the MRIQC group report from participant results. | Participant IQMs | Group reports |
| 10 | <a id="script-03-09"></a>[03_09_mriqc_outliers.R](../code/diagnostics/03_09_mriqc_outliers.R) | Flag session-level outliers in cohort MRIQC metrics. | Cohort IQMs | Outlier flags |
| 11 | <a id="script-03-10"></a>[03_10_make_bids_filters.py](../code/slurm/03_10_make_bids_filters.py) | Write per-participant BIDS filters for the selected sessions. | BIDS session labels | BIDS filters |
| 12 | <a id="script-03-11"></a>[03_11_run_fmriprep_bids_filter_array_all.sh](../code/slurm/03_11_run_fmriprep_bids_filter_array_all.sh) | Generate fMRIPrep Slurm job arrays for the filtered sessions. | Filters and BIDS | fMRIPrep array jobs |
| 13 | <a id="script-03-12"></a>[03_12_fmriprep_error_report.py](../code/diagnostics/03_12_fmriprep_error_report.py) | Classify fMRIPrep failures from Slurm logs and crash files. | fMRIPrep logs | Error summary |
| 14 | <a id="script-03-13"></a>[03_13_rerun_fmriprep_bold_create_job_array.sh](../code/slurm/03_13_rerun_fmriprep_bold_create_job_array.sh) | List participants with BOLD inputs and missing preprocessed BOLD for retry. | Incomplete runs | Retry array |
| 15 | <a id="script-03-14"></a>[03_14_fmriprep_rerun_synflag_array.slurm](../code/slurm/03_14_fmriprep_rerun_synflag_array.slurm) | Retry fMRIPrep with SyN correction when phase-encoding metadata permit it. | Retry array and BIDS | SyN derivatives |
| 16 | <a id="script-03-15"></a>[03_15_fmriprep_rerun_nosynflag_array.slurm](../code/slurm/03_15_fmriprep_rerun_nosynflag_array.slurm) | Retry fMRIPrep without SyN distortion correction. | Retry array and BIDS | Alternative derivatives |
| 17 | <a id="script-03-16"></a>[03_16_activate_when_idle.py](../code/diagnostics/03_16_activate_when_idle.py) | Enable registration logging after active workers finish. | Worker state | Logging activation |
| 18 | <a id="script-03-17"></a>[03_17_log_registration.py](../code/diagnostics/03_17_log_registration.py) | Run preprocessing with verbose registration logging. | Preprocessing command | Registration logs |
| 19 | <a id="script-03-18"></a>[03_18_ants_registration](../code/diagnostics/03_18_ants_registration) | Capture verbose output from the ANTs registration executable. | ANTs command arguments | Registration trace |
| 20 | <a id="script-03-19"></a>[03_19_export_processing_times.py](../code/diagnostics/03_19_export_processing_times.py) | Export per-stage and total processing times. | Attempt records | Timing tables |
| 21 | <a id="script-03-20"></a>[03_20_seeded_volume_workflow.py](../code/volume_workflow/03_20_seeded_volume_workflow.py) | Run the volume-only profile with fixed random seeds. | Volume configuration | Seeded volume derivatives |
| 22 | <a id="script-03-21"></a>[03_21_volume_workflow.py](../code/volume_workflow/03_21_volume_workflow.py) | Build, run and verify volume-only container jobs. | Volume configuration | Volume derivatives |
| 23 | <a id="script-03-22"></a>[03_22_qc_images.py](../code/volume_workflow/03_22_qc_images.py) | Measure voxel values and render QC mosaics. | Volume derivatives | Review images and statistics |
| 24 | <a id="script-03-23"></a>[03_23_audit_outputs.py](../code/volume_workflow/03_23_audit_outputs.py) | Audit the completeness and consistency of volume outputs. | Volume output tree | Output audit |
| 25 | <a id="script-03-24"></a>[03_24_repair_xcpd_metadata.py](../code/volume_workflow/03_24_repair_xcpd_metadata.py) | Restore missing spatial and temporal units in smoothed NIfTI headers. | Selected derivative metadata | Repaired metadata |
<!-- /scripts -->

## 🟩 Code relationships

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project · Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

### 🟨 Default session workflow

[Sessionwise preprocessing](../code/sessionwise_preprocessing/) is the default. The coordinator dispatches one verified pair at a time to each worker.

[![03_00 starts the dispatcher. The shared coordinator schedules verified pairs, runs MRIQC and fMRIPrep through the seeded session runner, and calls the publisher.](../../../.github/diagrams/03_00_code_session.png)](../../../.github/diagrams/03_00_code_session.png)

[Mermaid source](../../../.github/diagrams/03_00_code_session.mmd) · [Shared coordinator](../../support/start/support/imaging.py) · [Pair preparation](../../03-bids/docs/02_00_prepare_bids.md#stage-03-pair-preparation)

### 🟨 Optional Slurm jobs

Submit the [Slurm job arrays](../code/slurm/) separately and split retry candidates by SyN eligibility. Stage 06 also calls 03_09 for cohort MRIQC flags.

[![MRIQC group reports consume participant results. fMRIPrep jobs use BIDS filters, and their failure reports guide retries.](../../../.github/diagrams/03_00_code_slurm.png)](../../../.github/diagrams/03_00_code_slurm.png)

[Mermaid source](../../../.github/diagrams/03_00_code_slurm.mmd)

### 🟨 Optional session tools

The [diagnostic tools](../code/diagnostics/) operate on session jobs and their execution records.

[![Session tools log registration, recover interrupted jobs and summarize timing.](../../../.github/diagrams/03_00_code_tools.png)](../../../.github/diagrams/03_00_code_tools.png)

[Mermaid source](../../../.github/diagrams/03_00_code_tools.mmd)

### 🟨 Optional volume workflow

The [volume-only workflow](../code/volume_workflow/) has its own seeded runner and output checks.

[![The seeded volume runner produces derivatives for QC mosaics, header repair and output audits.](../../../.github/diagrams/03_00_code_volume.png)](../../../.github/diagrams/03_00_code_volume.png)

[Mermaid source](../../../.github/diagrams/03_00_code_volume.mmd)
