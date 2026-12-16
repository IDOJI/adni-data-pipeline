# 🟥 Test index

## 🟩 Study and workflow tests

| Test | Checks | Method |
|---|---|---|
| [test_source_qc.py](test_source_qc.py) | Source grades, conflicting records and deleted scans. | [Step 1 · source QC](../../01-selection/code/source_qc/01_01_audit_source_qc.py) |
| [test_image_selection.py](test_image_selection.py) | Selection through binding, duplicate exports and scan identity. | [Steps 1–3 · image selection](../../01-selection/code/image_selection/01_04_select_images.py) |
| [test_date_pairing.py](test_date_pairing.py) | Date-based EPI–T1w proposals and participant boundaries. | [Step 1 · scan pairing](../../01-selection/code/image_selection/01_07_pair_scans.py) |
| [test_direct_conversion.py](test_direct_conversion.py) | DICOM identity, repeated acquisitions and partial conversions. | [Step 2 · DICOM conversion](../../03-bids/code/02_03_convert_dicom.py) |
| [test_handoff.py](test_handoff.py) | Session handoffs, duplicate identifiers and QC flags. | [Step 3 · conversion handoff](../../03-bids/code/02_19_validate_handoff.py) |
| [test_bids_binding.py](test_bids_binding.py) | Acquisition identity, eligibility and verified file hashes. | [Step 3 · BIDS binding](../../03-bids/code/bids_identity/02_20_bind_images.py) |
| [test_verified_continuation.py](test_verified_continuation.py) | Reuse of existing outputs only for the bound EPI–T1w pair. | [Steps 3–4 · continuation](../../03-bids/code/bids_identity/02_23_verify_continuation.py) |
| [test_ants_iteration_logging.py](test_ants_iteration_logging.py) | Registration progress, exit status and untouched imaging arguments. | [Step 4 · ANTs logging](../../04-preprocessing/code/diagnostics/03_17_log_registration.py) |
| [test_ants_transport.py](test_ants_transport.py) | Stream forwarding, container arguments and cache identity. | [Step 4 · ANTs wrapper](../../04-preprocessing/code/diagnostics/03_18_ants_registration) |
| [test_imaging_scheduler.py](test_imaging_scheduler.py) | Resource budgets, job admission, shared leases and dry runs. | [Steps 4–5 · scheduler](../workflow/imaging_scheduler.py) |
| [test_independent_repository.py](test_independent_repository.py) | Idle cutover and workload-specific CPU limits. | [Steps 4–5 · source cutover](../workflow/00_17_independent_repository.py) |
| [test_live_service_handoff.py](test_live_service_handoff.py) | Runner identity, scientific options and shared compute limits. | [Steps 4–5 · service handoff](../workflow/00_18_live_services.py) |
| [test_local_batch.py](test_local_batch.py) | Batch admission, verified inputs and disk reserves. | [Steps 4–5 · local batch](../workflow/00_05_local_batch.py) |
| [test_failure_recovery.py](test_failure_recovery.py) | Retry admission, terminal failures and attempt history. | [Steps 4–5 · recovery](../workflow/00_15_recovery_runner.py) |
| [test_queue_watchdog.py](test_queue_watchdog.py) | Recovery of a stale controller and preservation of active work. | [Steps 4–5 · queue recovery](../workflow/00_14_queue_watchdog.py) |
| [test_rolling_and_qc_reports.py](test_rolling_and_qc_reports.py) | Queue refills, archival readiness and QC reports. | [Steps 4–5 · rolling queue](../workflow/00_06_rolling.py) |
| [test_runtime_relocation.py](test_runtime_relocation.py) | Idle relocation, absolute paths and occupied destinations. | [Steps 4–5 · runtime relocation](../workflow/00_16_runtime_relocation.py) |
| [test_source_archive_gate.py](test_source_archive_gate.py) | Copy completion, ZIP integrity and registered members. | [Steps 4–5 · archive admission](../workflow/00_09_source_archive_gate.py) |
| [test_source_review_skip.py](test_source_review_skip.py) | Source-review exclusions and pending statuses. | [Steps 4–6 · source review](../workflow/source_review.py) |
| [test_seed_policy.py](test_seed_policy.py) | Seed propagation, frozen runtimes and historical runner identity. | [Steps 4–5 · seed policy](../workflow/seed_policy.py) |
| [test_seed_transport.py](test_seed_transport.py) | Fixed-seed commands through logging, batch and recovery adapters. | [Steps 4–5 · seed transport](../../04-preprocessing/code/sessionwise_preprocessing/03_03_run_seeded_session.py) |
| [test_processing_time.py](test_processing_time.py) | Elapsed time, retries, relocation and missing timestamps. | [Steps 4–5 · receipt durations](../workflow/00_12_processing_time.py) |
| [test_processing_timing.py](test_processing_timing.py) | Docker lifecycle timing, pauses and failed attempts. | [Steps 4–5 · observed durations](../workflow/00_11_processing_timing.py) |
| [test_timing_contracts.py](test_timing_contracts.py) | Shared display format and distinct timing measurements. | [Steps 4–5 · duration display](../workflow/duration_display.py) |
| [test_volume_pipeline.py](volume_workflow/test_volume_pipeline.py) | Container commands, inputs and recovery for the volume profile. | [Step 4 · volume workflow](../../04-preprocessing/code/volume_workflow/03_21_volume_workflow.py) |
| [test_volume_qc_images.py](volume_workflow/test_volume_qc_images.py) | Voxel checks, review images and invalid inputs. | [Step 4 · image QC](../../04-preprocessing/code/volume_workflow/03_22_qc_images.py) |
| [test_volume_audit_outputs.py](volume_workflow/test_volume_audit_outputs.py) | Temporal alignment, provenance and incomplete outputs. | [Step 4 · volume audit](../../04-preprocessing/code/volume_workflow/03_23_audit_outputs.py) |
| [test_volume_repair_xcpd_metadata.py](volume_workflow/test_volume_repair_xcpd_metadata.py) | Metadata repair and unchanged voxel data. | [Step 4 · volume metadata](../../04-preprocessing/code/volume_workflow/03_24_repair_xcpd_metadata.py) |
| [test_xcpd_integrated.py](test_xcpd_integrated.py) | XCP-D run discovery, QC status and mixed configurations. | [Step 5 · XCP-D](../../05-postprocessing/code/xcpd_integrated_qc/04_02_run_xcpd.py) |
| [test_xcpd_consolidation.py](test_xcpd_consolidation.py) | Runtime paths, integrated source and explicit settings. | [Step 5 · XCP-D configuration](../../05-postprocessing/code/xcpd_integrated_qc/04_02_run_xcpd.py) |
| [test_xcpd_runtime_recovery.py](test_xcpd_runtime_recovery.py) | Execution overrides, failure monitoring and provenance. | [Step 5 · XCP-D recovery](../../05-postprocessing/code/xcpd_integrated_qc/04_02_run_xcpd.py) |
| [test_xcpd_offload.py](test_xcpd_offload.py) | Archive checks, safe transfer and retained evidence. | [Step 5 · verified transfer](../../05-postprocessing/code/xcpd_integrated_qc/04_06_offload_completed.py) |
| [test_s8_review_qc.py](test_s8_review_qc.py) | Per-session Euler review and incomplete QC evidence. | [Steps 5, 7 · imaging review](../../05-postprocessing/code/xcpd_integrated_qc/04_02_run_xcpd.py) |
| [test_atlas_adapters.py](test_atlas_adapters.py) | Acquisition frame gaps and UID-backed BIDS links. | [Step 5 · atlas inputs](../../05-postprocessing/code/atlas_bold/04_09_atlas_inputs.py) |
| [test_atlas_bold.py](test_atlas_bold.py) | Parcel means, image space, coverage and missing parcels. | [Step 5 · atlas signals](../../05-postprocessing/code/atlas_bold/04_11_extract_atlas_signals.py) |
| [test_thread_reproducibility.py](test_thread_reproducibility.py) | Thread trials, resource reservations and numerical comparisons. | [Step 5 · reproducibility](../../05-postprocessing/code/reproducibility/04_13_test_threads.py) |
| [test_analysis_export.py](test_analysis_export.py) | Frame identity, missing values, FC matrix shape and source hashes. | [Step 6 · analysis tables](../../06-export/code/05_01_analysis_tables.py) |
| [test_metrics_summary.py](test_metrics_summary.py) | Per-scan metrics, HTML reports and incomplete archives. | [Step 6 · scan summary](../../06-export/code/05_03_summarize_scans.py) |
| [test_mriqc_nonfinite.py](test_mriqc_nonfinite.py) | Missing or nonfinite IQMs and invalid cohort thresholds. | [Step 7 · cohort IQM review](../../04-preprocessing/code/diagnostics/03_09_mriqc_outliers.R) |
| [test_motion_duration.py](test_motion_duration.py) | Motion thresholds, retained time and overlapping excluded frames. | [Step 7 · motion review](../../07-quality-control/code/06_01_motion_duration.py) |
| [test_clinical_validation.py](test_clinical_validation.py) | Visit ties, conflicting diagnoses and longitudinal matches. | [Step 7 · clinical validation](../../07-quality-control/code/06_06_validate_clinical.py) |
| [test_final_inclusion.py](test_final_inclusion.py) | Source QC, clinical evidence and confirmed exclusions. | [Step 7 · final inclusion](../../07-quality-control/code/06_07_validate_inclusion.py) |
| [test_fc_harmonization.py](test_fc_harmonization.py) | Connectome selection, ComBat agreement and insufficient evidence. | [Step 8 · FC harmonization](../../08-harmonization/code/fc_harmonization/07_01_harmonize_cohort.py) |
| [test_study_commands.py](test_study_commands.py) | Study entry points, stage handoffs and older result layouts. | [Steps 1–8 · study commands](../start/support/study.py) |
| [test_study_archive.py](test_study_archive.py) | Legacy holds, portable ZIPs, conflicting evidence and joint imaging review. | [Archive commands](../workflow/00_26_archive.py) |
| [test_study_derivatives.py](test_study_derivatives.py) | Per-session publication, distinct anatomy and incomplete runs. | [Steps 4–5 · study derivatives](../start/support/derivatives.py) |
| [test_pipeline_error_workbook.py](test_pipeline_error_workbook.py) | Shared workbook, concurrent appends and evidence for skips or failures. | [Steps 1–8 · error reporting](../start/support/error_log.py) |
| [test_study_review.py](test_study_review.py) | Revised binding selection, repeatable preview, deferred reviews and finalization. | [Steps 4 and 7 · imaging review](../start/support/imaging.py) |
| [test_layout.py](test_layout.py) | Numbered stage files, GitHub links and historical commands. | [Setup · repository layout](../00_00_setup.py) |
| [test_protocol_source.py](test_protocol_source.py) | Source hashes, original attribution and modified checkouts. | [Setup · provenance](../workflow/protocol_source.py) |
| [test_reproducibility.py](test_reproducibility.py) | Public and synthetic examples, numerical differences and missing data. | [Validation · example outputs](../reproducibility/00_23_compare_outputs.py) |
| [test_workflow.py](test_workflow.py) | Installation checks, external configurations and dry runs. | [Setup · workflow inspection](../workflow/00_03_inspect_pipeline.py) |

## 🟩 Pairing example and study tests

| Test | Checks | Method |
|---|---|---|
| [test_pairing_example.py](test_pairing_example.py) | Two synthetic verified sessions, a held tie and external output paths. | [Offline example](../reproducibility/00_24_run_pairing_example.py) |
| [test_pairing_study.py](test_pairing_study.py) | Date-window comparisons and paired study planning. | [Study entry point](../workflow/00_25_pairing_study.py) |
| [test_pairing_exports.py](test_pairing_exports.py) | Paired export validation and connectivity comparisons. | [Connectivity evaluation](../workflow/paired_connectivity.py) |
| [test_paired_review.py](test_paired_review.py) | Session identity, masked review panels and rater agreement. | [Registration review](../workflow/paired_review.py) |
| [test_pairing_figures.py](test_pairing_figures.py) | Aggregate figures, missing values and exclusion of identifiers. | [Study figures](../workflow/pairing_figures.py) |

## 🟩 Original protocol utility tests

| Test | Checks | Method |
|---|---|---|
| [test_config_tools.py](../pipeline/utils/tests/test_config_tools.py) | YAML loading and nested settings. | [Setup · configuration](../pipeline/utils/00_02_config_tools.py) |
| [test_create_dicom_dir_csv.py](../pipeline/utils/tests/test_create_dicom_dir_csv.py) | DICOM inventory rows and missing configuration. | [Step 2 · DICOM inventory](../../03-bids/code/02_01_create_dicom_dir_csv.sh) |
| [test_clinica_scripts.py](../pipeline/utils/tests/test_clinica_scripts.py) | Archived Clinica job creation and participant merges. | [Step 3 · historical conversion](../provenance/legacy_clinica/s4_clinica/README.md) |
| [test_insert_philips_slicetiming.py](../pipeline/utils/tests/test_insert_philips_slicetiming.py) | Philips slice timing, matching and sidecars. | [Step 3 · slice timing](../../03-bids/code/02_04_insert_philips_slicetiming.py) |
| [test_create_mastersheet_main.py](../pipeline/utils/tests/test_create_mastersheet_main.py) | Metadata table orchestration and missing paths. | [Step 3 · metadata table](../../03-bids/code/post_clinica_qc/create_mastersheet/02_05_build_mastersheet.py) |
| [test_run_session_heuristics.py](../pipeline/utils/tests/test_run_session_heuristics.py) | Expected session QC report outputs. | [Step 3 · session QC](../../03-bids/code/post_clinica_qc/create_report/02_14_run_session_heuristics.py) |
| [test_mriqc_scripts.py](../pipeline/utils/tests/test_mriqc_scripts.py) | MRIQC Slurm settings, inputs and job commands. | [Step 4 · MRIQC Slurm](../../04-preprocessing/code/slurm/03_07_mriqc_participant.slurm) |
| [test_fmriprep_scripts.py](../pipeline/utils/tests/test_fmriprep_scripts.py) | Filtered fMRIPrep Slurm jobs and required inputs. | [Step 4 · fMRIPrep Slurm](../../04-preprocessing/code/slurm/03_11_run_fmriprep_bids_filter_array_all.sh) |
| [test_finalize_inclusion.py](../pipeline/utils/tests/test_finalize_inclusion.py) | MRIQC flags and sitewise Euler QC. | [Step 7 · imaging inclusion](../../07-quality-control/code/06_04_finalize_inclusion.py) |
| [test_collect_sample_sizes.py](../pipeline/utils/tests/test_collect_sample_sizes.py) | Participant and session counts and per-stage attrition. | [Step 7 · sample counts](../../07-quality-control/code/06_08_collect_sample_sizes.py) |
| [test_make_sample_size_table.py](../pipeline/utils/tests/test_make_sample_size_table.py) | Manual counts, derived attrition and table rendering. | [Step 7 · sample-size table](../../07-quality-control/code/06_09_make_sample_size_table.py) |
