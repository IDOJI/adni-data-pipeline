# Step 4B · Scripts

| Origin<br>🟢 statMIND<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [03_00_preprocess.py](03_00_preprocess.py) | **Default** · entry point | [Run MRIQC and fMRIPrep on verified BOLD–T1w pairs.](#script-03-00) |
| 🟡 | [_03_01_imaging.py](sessionwise_preprocessing/_03_01_imaging.py) | **Default** | [Dispatch stage commands and schedule eligible pairs.](#script-03-01) |
| 🟡 | [_03_02_make_source_manifest.py](sessionwise_preprocessing/_03_02_make_source_manifest.py) | **Default** | [Check the session’s T1w and BOLD inputs and record their hashes.](#script-03-02) |
| 🟡 | [_03_03_run_seeded_session.py](sessionwise_preprocessing/_03_03_run_seeded_session.py) | **Default** | [Run sessionwise preprocessing with fixed random seeds.](#script-03-03) |
| 🟡 | [_03_04_run_session.py](sessionwise_preprocessing/_03_04_run_session.py) | **Default** | [Build and execute MRIQC and fMRIPrep container commands.](#script-03-04) |
| 🟡 | [_03_06_publish_pairs.py](sessionwise_preprocessing/_03_06_publish_pairs.py) | **Default** | [Publish verified derivatives by participant and acquisition-date pair.](#script-03-06) |
| 🟢 | [03_09_mriqc_outliers.R](diagnostics/03_09_mriqc_outliers.R) | **Default** · Step 7 IQMs | [Flag session-level outliers in cohort MRIQC metrics.](#script-03-09) |
| 🟡 | [_03_05_observe_session.py](sessionwise_preprocessing/_03_05_observe_session.py) | As needed · Session recovery | [Recover logs and exit status when the host runner loses a container.](#script-03-05) |
| 🟢 | [03_07_mriqc_participant.slurm](slurm/03_07_mriqc_participant.slurm) | As needed · Slurm | [Generate participant-level MRIQC job arrays for Slurm.](#script-03-07) |
| 🟢 | [03_08_mriqc_group.slurm](slurm/03_08_mriqc_group.slurm) | As needed · Slurm | [Build the MRIQC group report from participant results.](#script-03-08) |
| 🟢 | [03_10_make_bids_filters.py](slurm/03_10_make_bids_filters.py) | As needed · Slurm | [Write per-participant BIDS filters for the selected sessions.](#script-03-10) |
| 🟢 | [03_11_run_fmriprep_bids_filter_array_all.sh](slurm/03_11_run_fmriprep_bids_filter_array_all.sh) | As needed · Slurm | [Generate fMRIPrep Slurm job arrays for the filtered sessions.](#script-03-11) |
| 🟢 | [03_12_fmriprep_error_report.py](diagnostics/03_12_fmriprep_error_report.py) | As needed · Slurm | [Classify fMRIPrep failures from Slurm logs and crash files.](#script-03-12) |
| 🟢 | [03_13_rerun_fmriprep_bold_create_job_array.sh](slurm/03_13_rerun_fmriprep_bold_create_job_array.sh) | As needed · Slurm | [List participants with BOLD inputs and missing preprocessed BOLD for retry.](#script-03-13) |
| 🟢 | [03_14_fmriprep_rerun_synflag_array.slurm](slurm/03_14_fmriprep_rerun_synflag_array.slurm) | As needed · Slurm | [Retry fMRIPrep with SyN correction when phase-encoding metadata permit it.](#script-03-14) |
| 🟢 | [03_15_fmriprep_rerun_nosynflag_array.slurm](slurm/03_15_fmriprep_rerun_nosynflag_array.slurm) | As needed · Slurm | [Retry fMRIPrep without SyN distortion correction.](#script-03-15) |
| 🟡 | [03_16_activate_when_idle.py](diagnostics/03_16_activate_when_idle.py) | As needed · ANTs logging | [Enable registration logging after active workers finish.](#script-03-16) |
| 🟡 | [_03_17_log_registration.py](diagnostics/_03_17_log_registration.py) | As needed · ANTs logging | [Run preprocessing with verbose registration logging.](#script-03-17) |
| 🟡 | [03_18_ants_registration](diagnostics/03_18_ants_registration) | As needed · ANTs logging | [Capture verbose output from the ANTs registration executable.](#script-03-18) |
| 🟡 | [03_19_export_processing_times.py](diagnostics/03_19_export_processing_times.py) | As needed · Timing reports | [Export per-stage and total processing times.](#script-03-19) |
| 🟡 | [03_20_seeded_volume_workflow.py](volume_workflow/03_20_seeded_volume_workflow.py) | As needed · Volume-only profile | [Run the volume-only profile with fixed random seeds.](#script-03-20) |
| 🟡 | [_03_21_volume_workflow.py](volume_workflow/_03_21_volume_workflow.py) | As needed · Volume-only profile | [Build, run and verify volume-only container jobs.](#script-03-21) |
| 🟡 | [03_22_qc_images.py](volume_workflow/03_22_qc_images.py) | As needed · Volume-only profile | [Measure voxel values and render QC mosaics.](#script-03-22) |
| 🟡 | [_03_23_audit_outputs.py](volume_workflow/_03_23_audit_outputs.py) | As needed · Volume-only profile | [Audit the completeness and consistency of volume outputs.](#script-03-23) |
| 🟡 | [_03_24_repair_xcpd_metadata.py](volume_workflow/_03_24_repair_xcpd_metadata.py) | As needed · Volume-only profile | [Restore missing spatial and temporal units in smoothed NIfTI headers.](#script-03-24) |

| Settings and dependencies | Use | Role |
|---|---|---|
| [local_batch.seeded.example.json](sessionwise_preprocessing/local_batch.seeded.example.json) | **Default** | Seeded session defaults and pinned images. |
| [local_batch.example.json](sessionwise_preprocessing/local_batch.example.json) | As needed | Local batch template. |
| [config.seeded.example.json](volume_workflow/config.seeded.example.json) · [config.example.json](volume_workflow/config.example.json) | As needed | Volume-only templates. |

<a id="script-03-00"></a>

## [03_00_preprocess.py](03_00_preprocess.py)

Binding and BIDS → Native derivatives and handoff.

<a id="script-03-01"></a>

## [_03_01_imaging.py](sessionwise_preprocessing/_03_01_imaging.py)

Study and action → Stage execution.

<a id="script-03-02"></a>

## [_03_02_make_source_manifest.py](sessionwise_preprocessing/_03_02_make_source_manifest.py)

Source images and sidecars → File hashes.

<a id="script-03-03"></a>

## [_03_03_run_seeded_session.py](sessionwise_preprocessing/_03_03_run_seeded_session.py)

Session configuration → Seeded execution record.

<a id="script-03-04"></a>

## [_03_04_run_session.py](sessionwise_preprocessing/_03_04_run_session.py)

Isolated BIDS and filters → Images, confounds and IQMs.

<a id="script-03-06"></a>

## [_03_06_publish_pairs.py](sessionwise_preprocessing/_03_06_publish_pairs.py)

Verified stage outputs → Published pair.

<a id="script-03-09"></a>

## [03_09_mriqc_outliers.R](diagnostics/03_09_mriqc_outliers.R)

Cohort IQMs → Outlier flags.

<a id="script-03-05"></a>

## [_03_05_observe_session.py](sessionwise_preprocessing/_03_05_observe_session.py)

Running containers → Observation records.

<a id="script-03-07"></a>

## [03_07_mriqc_participant.slurm](slurm/03_07_mriqc_participant.slurm)

BIDS participant → Participant IQMs.

<a id="script-03-08"></a>

## [03_08_mriqc_group.slurm](slurm/03_08_mriqc_group.slurm)

Participant IQMs → Group reports.

<a id="script-03-10"></a>

## [03_10_make_bids_filters.py](slurm/03_10_make_bids_filters.py)

BIDS session labels → BIDS filters.

<a id="script-03-11"></a>

## [03_11_run_fmriprep_bids_filter_array_all.sh](slurm/03_11_run_fmriprep_bids_filter_array_all.sh)

Filters and BIDS → fMRIPrep array jobs.

<a id="script-03-12"></a>

## [03_12_fmriprep_error_report.py](diagnostics/03_12_fmriprep_error_report.py)

fMRIPrep logs → Error summary.

<a id="script-03-13"></a>

## [03_13_rerun_fmriprep_bold_create_job_array.sh](slurm/03_13_rerun_fmriprep_bold_create_job_array.sh)

Incomplete runs → Retry array.

<a id="script-03-14"></a>

## [03_14_fmriprep_rerun_synflag_array.slurm](slurm/03_14_fmriprep_rerun_synflag_array.slurm)

Retry array and BIDS → SyN derivatives.

<a id="script-03-15"></a>

## [03_15_fmriprep_rerun_nosynflag_array.slurm](slurm/03_15_fmriprep_rerun_nosynflag_array.slurm)

Retry array and BIDS → Alternative derivatives.

<a id="script-03-16"></a>

## [03_16_activate_when_idle.py](diagnostics/03_16_activate_when_idle.py)

Worker state → Logging activation.

<a id="script-03-17"></a>

## [_03_17_log_registration.py](diagnostics/_03_17_log_registration.py)

Preprocessing command → Registration logs.

<a id="script-03-18"></a>

## [03_18_ants_registration](diagnostics/03_18_ants_registration)

ANTs command arguments → Registration trace.

<a id="script-03-19"></a>

## [03_19_export_processing_times.py](diagnostics/03_19_export_processing_times.py)

Attempt records → Timing tables.

<a id="script-03-20"></a>

## [03_20_seeded_volume_workflow.py](volume_workflow/03_20_seeded_volume_workflow.py)

Volume configuration → Seeded volume derivatives.

<a id="script-03-21"></a>

## [_03_21_volume_workflow.py](volume_workflow/_03_21_volume_workflow.py)

Volume configuration → Volume derivatives.

<a id="script-03-22"></a>

## [03_22_qc_images.py](volume_workflow/03_22_qc_images.py)

Volume derivatives → Review images and statistics.

<a id="script-03-23"></a>

## [_03_23_audit_outputs.py](volume_workflow/_03_23_audit_outputs.py)

Volume output tree → Output audit.

<a id="script-03-24"></a>

## [_03_24_repair_xcpd_metadata.py](volume_workflow/_03_24_repair_xcpd_metadata.py)

Selected derivative metadata → Repaired metadata.
