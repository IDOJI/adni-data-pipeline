# 03 · Preprocess with fMRIPrep

```sh
python 03-preprocessing/03_00_preprocess.py "$STUDY" --bids "$STUDY/02-bids/rawdata"
```

Add `--dry-run` to preview available slots and the limiting resource. Use `--max-cpus`, `--max-memory-gib` or `--max-jobs` to cap this run. The scheduler measures the first eligible acquisition and rechecks CPU, memory and free space before starting another. Each stage records its measured profile and `*-schedule.jsonl` in `$STUDY/03-imaging/resources/`. Compare `validated_acquisitions_per_hour` in the `batch_completed` records for whole-batch throughput.

## Input

Pass the raw BIDS root verified in stage 02. The command reads `$STUDY/02-bids/binding/07.binding-receipt.json`, `$STUDY/license.txt` and `$STUDY/templateflow/` by default. [Setup](../support/docs/installation.md)

```text
$STUDY/02-bids/
├── binding/07.binding-receipt.json
└── rawdata/                                      ← --bids
    ├── dataset_description.json
    └── sub-ADNI999S9999/ses-20200101/
        ├── anat/
        │   ├── sub-ADNI999S9999_ses-20200101_run-01_T1w.nii.gz
        │   └── sub-ADNI999S9999_ses-20200101_run-01_T1w.json
        └── func/
            ├── sub-ADNI999S9999_ses-20200101_task-rest_run-01_bold.nii.gz
            └── sub-ADNI999S9999_ses-20200101_task-rest_run-01_bold.json
```

The runner verifies each copy against its source hash and mounts one pair read-only. It assigns the following names inside the container.

```text
/data/
├── dataset_description.json
└── sub-ADNI999S9999/ses-20200101/
    ├── anat/
    │   ├── sub-ADNI999S9999_ses-20200101_T1w.nii.gz
    │   └── sub-ADNI999S9999_ses-20200101_T1w.json
    └── func/
        ├── sub-ADNI999S9999_ses-20200101_task-rest_bold.nii.gz
        └── sub-ADNI999S9999_ses-20200101_task-rest_bold.json
```

## Processing order

```mermaid
flowchart TD
    A["Check resources and verified EPI–T1 pair"] --> B["Check intake eligibility"]
    B -->|Held| H["Record the reason"]
    B -->|Eligible| C["MRIQC · measure T1w and BOLD quality"]
    C --> D["fMRIPrep · extract brain, segment T1w and reconstruct surfaces"]
    C --> E["Build BOLD reference and estimate head motion"]
    D --> F["Estimate SyN distortion correction and BOLD-to-T1w alignment"]
    E --> F
    E --> G["Correct slice timing when usable metadata are present"]
    F --> I["Apply transforms and resample BOLD to output spaces"]
    G --> I
    I --> J["Verify images, confounds, HTML reports and run records"]
    J --> K["Publish the pair · preprocessing complete"]
```

Stop here for native fMRIPrep derivatives. Open `03-imaging/results/<PTID>/<pair>/fmriprep/` in the study. To denoise the same runs, continue with [04 · XCP-D](../04-postprocessing/README.md). [fMRIPrep 25.2.7 methods](https://fmriprep.org/en/25.2.7/workflows.html)

## Scripts

Rows 03.07–03.19 cover Slurm, cohort QC, retries and logging. Rows 03.20–03.24 belong to the separate volume workflow.

<!-- scripts -->
| Order | Code | Task | Input | Output |
|---|---|---|---|---|
| 03.00 | [03_00_preprocess.py](03_00_preprocess.py) | Run intake, MRIQC and fMRIPrep for verified pairs. | Binding and BIDS | Native derivatives and handoff |
| 03.01 | [03_01_imaging.py](03_01_imaging.py) | Dispatch imaging, export and review commands. | Study and action | Stage execution |
| 03.02 | [03_02_make_source_manifest.py](sessionwise_preprocessing/03_02_make_source_manifest.py) | Hash the session’s source files. | Source images and sidecars | File hashes |
| 03.03 | [03_03_run_seeded_session.py](sessionwise_preprocessing/03_03_run_seeded_session.py) | Run the fixed-seed session workflow. | Session configuration | Seeded execution record |
| 03.04 | [03_04_run_session.py](sessionwise_preprocessing/03_04_run_session.py) | Build and execute MRIQC and fMRIPrep commands. | Isolated BIDS and filters | Images, confounds and IQMs |
| 03.05 | [03_05_observe_session.py](sessionwise_preprocessing/03_05_observe_session.py) | Record the status of existing containers. | Running containers | Observation records |
| 03.06 | [03_06_publish_pairs.py](sessionwise_preprocessing/03_06_publish_pairs.py) | Publish verified MRIQC and fMRIPrep derivatives. | Verified stage outputs | Published pair |
| 03.07 | [03_07_mriqc_participant.slurm](mriqc/03_07_mriqc_participant.slurm) | Run participant-level MRIQC on Slurm. | BIDS participant | Participant IQMs |
| 03.08 | [03_08_mriqc_group.slurm](mriqc/03_08_mriqc_group.slurm) | Aggregate MRIQC reports on Slurm. | Participant IQMs | Group reports |
| 03.09 | [03_09_mriqc_outliers.R](mriqc/03_09_mriqc_outliers.R) | Fit cohort MRIQC outlier models. | Cohort IQMs | Outlier flags |
| 03.10 | [03_10_make_bids_filters.py](fmriprep/03_10_make_bids_filters.py) | Build participant and session BIDS filters. | BIDS session labels | BIDS filters |
| 03.11 | [03_11_run_fmriprep_bids_filter_array_all.sh](fmriprep/03_11_run_fmriprep_bids_filter_array_all.sh) | Launch filtered fMRIPrep Slurm jobs. | Filters and BIDS | fMRIPrep array jobs |
| 03.12 | [03_12_fmriprep_error_report.py](fmriprep/03_12_fmriprep_error_report.py) | Summarize fMRIPrep errors by cause. | fMRIPrep logs | Error summary |
| 03.13 | [03_13_rerun_fmriprep_bold_create_job_array.sh](fmriprep/03_13_rerun_fmriprep_bold_create_job_array.sh) | Build a retry array for incomplete BOLD runs. | Incomplete runs | Retry array |
| 03.14 | [03_14_fmriprep_rerun_synflag_array.slurm](fmriprep/03_14_fmriprep_rerun_synflag_array.slurm) | Retry the SyN-enabled Slurm profile. | Retry array and BIDS | SyN derivatives |
| 03.15 | [03_15_fmriprep_rerun_nosynflag_array.slurm](fmriprep/03_15_fmriprep_rerun_nosynflag_array.slurm) | Retry the Slurm profile without the SyN flag. | Retry array and BIDS | Alternative derivatives |
| 03.16 | [03_16_activate_when_idle.py](ants_iteration_logging/03_16_activate_when_idle.py) | Enable verbose registration logging when workers finish. | Worker state | Logging activation |
| 03.17 | [03_17_log_registration.py](ants_iteration_logging/03_17_log_registration.py) | Run preprocessing with registration logging. | Preprocessing command | Registration logs |
| 03.18 | [03_18_ants_registration](ants_iteration_logging/03_18_ants_registration) | Forward ANTs arguments and capture verbose output. | ANTs command arguments | Registration trace |
| 03.19 | [03_19_export_processing_times.py](processing_timing/03_19_export_processing_times.py) | Summarize stage durations from execution records. | Attempt records | Timing tables |
| 03.20 | [03_20_seeded_volume_workflow.py](volume_workflow/03_20_seeded_volume_workflow.py) | Run the fixed-seed volume workflow. | Volume configuration | Seeded volume derivatives |
| 03.21 | [03_21_volume_workflow.py](volume_workflow/03_21_volume_workflow.py) | Run the alternative volume-based pipeline. | Volume configuration | Volume derivatives |
| 03.22 | [03_22_qc_images.py](volume_workflow/03_22_qc_images.py) | Check voxel values and render review images. | Volume derivatives | Review images and statistics |
| 03.23 | [03_23_audit_outputs.py](volume_workflow/03_23_audit_outputs.py) | Verify volume-workflow outputs. | Volume output tree | Output audit |
| 03.24 | [03_24_repair_xcpd_metadata.py](volume_workflow/03_24_repair_xcpd_metadata.py) | Repair known missing output metadata. | Selected derivative metadata | Repaired metadata |
<!-- /scripts -->
