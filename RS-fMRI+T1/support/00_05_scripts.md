# Shared utilities

| Code | Purpose |
|---|---|
| [00_00_check_layout.py](../🔴00-installation/code/00_00_check_layout.py) | Check the numbered study directories without writing to the checkout. |
| [00_01_env_setup.sh](pipeline/00_01_env_setup.sh) | Prepare the protocol environment. |
| [_00_02_config_tools.py](pipeline/utils/_00_02_config_tools.py) | Read the protocol configuration from shell or Python. |
| [00_03_inspect_pipeline.py](workflow/00_03_inspect_pipeline.py) | Check the installation and inspect protocol commands. |
| [00_04_local_batch_seeded.py](workflow/00_04_local_batch_seeded.py) | Launch fixed-seed batch processing. |
| [_00_05_local_batch.py](workflow/_00_05_local_batch.py) | Schedule verified imaging pairs on one host. |
| [_00_06_rolling.py](workflow/_00_06_rolling.py) | Maintain a bounded participant queue. |
| [_00_07_queue_service.py](workflow/_00_07_queue_service.py) | Run the preprocessing queue controller. |
| [00_08_verified_batch_feed.py](workflow/00_08_verified_batch_feed.py) | Admit new pairs after verified archival. |
| [00_09_source_archive_gate.py](workflow/00_09_source_archive_gate.py) | Verify source archives before admitting pairs. |
| [_00_10_cpu_budget.py](workflow/_00_10_cpu_budget.py) | Enforce the shared CPU budget. |
| [00_11_processing_timing.py](workflow/00_11_processing_timing.py) | Record task durations from Docker events. |
| [_00_12_processing_time.py](workflow/_00_12_processing_time.py) | Read stage durations from execution records. |
| [00_13_capture_exits.py](workflow/00_13_capture_exits.py) | Capture container exit records during a handoff. |
| [00_14_queue_watchdog.py](workflow/00_14_queue_watchdog.py) | Restart a stale queue controller. |
| [00_15_recovery_runner.py](workflow/00_15_recovery_runner.py) | Resume work from a frozen preprocessing profile. |
| [00_16_runtime_relocation.py](workflow/00_16_runtime_relocation.py) | Move an idle runtime and preserve recorded paths. |
| [_00_19_iqm_seeded.py](workflow/_00_19_iqm_seeded.py) | Run the Step 7 MRIQC outlier model with fixed seeds. |
| [00_20_source_review_metrics.py](workflow/00_20_source_review_metrics.py) | Apply reviewed exclusions to archived metrics. |
| [00_23_compare_outputs.py](reproducibility/00_23_compare_outputs.py) | Compare numerical outputs and identity evidence. |
| [00_25_pairing_study.py](workflow/00_25_pairing_study.py) | Compare selection policies, plan and verify paired inputs, prepare review panels, assess FC and generate study reports. |
| [00_27_test_threads.py](reproducibility/thread_trials/00_27_test_threads.py) | Plan and run isolated thread trials. |
| [00_28_priority.py](reproducibility/thread_trials/00_28_priority.py) | Reserve worker capacity for the experiment. |
| [_00_29_execute_thread_trials.py](reproducibility/thread_trials/_00_29_execute_thread_trials.py) | Run fMRIPrep and XCP-D at each thread setting. |
| [_00_30_compare_thread_trials.py](reproducibility/thread_trials/_00_30_compare_thread_trials.py) | Compare trial outputs with reference tolerances. |
| [00_31_pipeline_manager.py](gui/00_31_pipeline_manager.py) | Serve the Step 3 GUI. |
| [00_32_run_step3.py](gui/00_32_run_step3.py) | Run Step 3 for the GUI internally. |

## Shared modules

| File | Role | Used by |
|---|---|---|
| [_shared.py](pipeline/_shared.py) | Read tables, hash inputs and verify output bundles. | [Steps 1–9 · study methods](../🔴02-dicom-to-nifti/code/_02_03_convert_dicom.py) |
| [_scan_contract.py](pipeline/_scan_contract.py) | Normalize scan identities and verify BIDS sidecar evidence. | [Steps 1–9 · scan identity](../🔴03-bids/code/internal/_02_25_original_to_bids.py) |
| [_qc_tables.py](pipeline/_qc_tables.py) | Read source QC tables and match NFQ rows to acquisitions. | [Steps 1 and 4A · source QC](../🔴04-preprocessing-fMRIPrep/a-preparation/code/internal/metadata/_02_28_recover_timing.py) |
| [_scanner_evidence.py](pipeline/_scanner_evidence.py) | Normalize and compare scanner metadata. | [Steps 1 and 4A · scan identity](../🔴04-preprocessing-fMRIPrep/a-preparation/code/internal/bids_identity/_02_20_bind_images.py) |
| [_phase_evidence.py](pipeline/_phase_evidence.py) | Compare phase directions with acquisition records and voxel orientation. | [Steps 4A and 7 · phase encoding](../🔴04-preprocessing-fMRIPrep/a-preparation/code/internal/metadata/_02_27_restore_phase_encoding.py) |
| [_bound_plans.py](pipeline/_bound_plans.py) | Check BIDS identities, binding receipts and authorized pairs. | [Steps 4A–4B · binding](../🔴04-preprocessing-fMRIPrep/a-preparation/code/internal/bids_identity/_02_26_bind_pairs.py) |
| [_participant_metadata.py](pipeline/_participant_metadata.py) | Validate participant records and matched Image IDs. | [Step 3](../🔴03-bids/README.md) |
| [_scan_age.py](pipeline/_scan_age.py) | Restore scan age and source QC across batches. | [Step 7](../🔴07-quality-control/README.md) |
| [_export_selection.py](pipeline/_export_selection.py) | Verify final eligibility and copy selected BIDS sessions. | [Step 8](../🔴08-export/README.md) |
| [_session_mapping.py](pipeline/_session_mapping.py) | Check session labels, Image IDs and dates against the selected pairs. | [Steps 4B–9 · session checks](../🔴08-export/code/_05_01_analysis_tables.py) |
| [_completed_pair.py](pipeline/_completed_pair.py) | Verify recorded inputs, execution receipts and published pair identities. | [Steps 4B–5 · completion checks](../🔴04-preprocessing-fMRIPrep/b-preprocessing/code/internal/bids_identity/_02_23_verify_continuation.py) |
| [_preprocessed_pairs.py](pipeline/_preprocessed_pairs.py) | Verify the preprocessing receipt, archive links and derivative hashes. | [Steps 4B–5 · handoff verification](../🔴05-postprocessing-XCP-D/code/internal/xcpd_integrated_qc/_04_17_postprocessing.py) |
| [_imaging_metrics.py](pipeline/_imaging_metrics.py) | Calculate motion and assess Euler numbers by session. | [Steps 5 and 7 · imaging metrics](../🔴07-quality-control/code/_06_04_finalize_inclusion.py) |
| [_xcpd_contract.py](pipeline/_xcpd_contract.py) | Read run identities, configuration hashes and derivative tables. | [Steps 5–9 · XCP-D records](../🔴05-postprocessing-XCP-D/code/internal/xcpd_integrated_qc/_04_02_run_xcpd.py) |
| [_xcpd_review.py](pipeline/_xcpd_review.py) | Reopen completed runs and combine cohort flags with visual decisions. | [Steps 5 and 7 · cohort QC](../🔴07-quality-control/code/_06_11_cohort_review.py) |
| [_imaging.py](start/_imaging.py) | Check resources, read cohort records and verify phase evidence. | [Steps 4B–5 and 7 · imaging checks](../🔴07-quality-control/code/_06_11_cohort_review.py) |
| [\_\_init\_\_.py](pipeline/utils/__init__.py) | Expose the protocol utilities package. | [Step 4A · Philips slice timing](../🔴04-preprocessing-fMRIPrep/a-preparation/code/internal/metadata/_02_04_insert_philips_slicetiming.py) |
| [_subject_outputs.py](start/_subject_outputs.py) | Publish and verify each participant’s Step 4B and Step 5 files. | [Participant folders](docs/00_18_study_folder_by_stage.md#stage-05) |
| [_study.py](start/_study.py) | Parse study paths and lock stage outputs. | [Steps 1–9 · study commands](../🔴03-bids/code/02_00_prepare_bids.py) |
| [_imaging_resources.py](workflow/_imaging_resources.py) | Measure Docker, host and filesystem limits. | [Steps 4B–5 · resource planning](workflow/_imaging_scheduler.py) |
| [_study_archive.py](workflow/_study_archive.py) | Discover current and legacy study files by participant. | [Archive commands](../🔴06-archive-merge/code/06_00_archive.py) |
| [_clinical_identity.py](pipeline/_clinical_identity.py) | Check participant IDs and confirmed slice timing absence. | [Step 7](../🔴07-quality-control/README.md) |
| [_archive_clinical.py](workflow/_archive_clinical.py) | Select and verify optional participant-specific clinical records. | [Step 6](../🔴06-archive-merge/README.md) |
| [_archive_batch.py](workflow/_archive_batch.py) | Bind processing settings and original files to each participant. | [Step 6](../🔴06-archive-merge/README.md) |
| [_archive_subjects.py](workflow/_archive_subjects.py) | Compare participant mappings with scan identities and hashes. | [Step 6](../🔴06-archive-merge/README.md) |
| [_archive_files.py](workflow/_archive_files.py) | Stream and verify ZIP64 payloads. | [Archive commands](../🔴06-archive-merge/code/06_00_archive.py) |
| [_archive_merge.py](workflow/_archive_merge.py) | Check identities and rebuild the BIDS cohort. | [Archive commands](../🔴06-archive-merge/code/06_00_archive.py) |
| [_archive_review.py](workflow/_archive_review.py) | Verify relocated evidence for joint imaging review. | [Step 7](../🔴07-quality-control/README.md) |
| [_imaging_scheduler.py](workflow/_imaging_scheduler.py) | Reserve capacity and admit independent acquisitions. | [Steps 4B–5 · acquisition scheduling](../🔴04-preprocessing-fMRIPrep/b-preprocessing/code/internal/sessionwise_preprocessing/_03_01_imaging.py) |
| [_compute_slots.py](workflow/_compute_slots.py) | Count occupied participant slots for the legacy queue. | [Steps 4B–5 · legacy queue](workflow/_00_07_queue_service.py) |
| [_duration_display.py](workflow/_duration_display.py) | Format durations for execution reports. | [Steps 4B–5 · timing reports](workflow/_00_12_processing_time.py) |
| [_protocol_source.py](workflow/_protocol_source.py) | Verify source identity, upstream attribution and Git pins. | [Setup · source checks](workflow/00_03_inspect_pipeline.py) |
| [_seed_policy.py](workflow/_seed_policy.py) | Map numbered runners to historical seed receipt paths. | [Steps 4B–5 · seeded execution](../🔴04-preprocessing-fMRIPrep/b-preprocessing/code/optional/sessionwise/03_03_run_seeded_session.py) |
| [fixed_seed_v1/seed_policy.py](workflow/fixed_seed_v1/seed_policy.py) | Freeze seed settings and build seeded container commands. | [Steps 4B–5 · fixed-seed implementation](workflow/_seed_policy.py) |
| [_source_review.py](workflow/_source_review.py) | Read and apply documented source-review exclusions. | [Steps 4B–6 · source review](workflow/00_20_source_review_metrics.py) |
| [_derivatives.py](start/_derivatives.py) | Publish and verify the cohort derivative dataset. | [Steps 4B–5 · derivative publication](pipeline/_preprocessed_pairs.py) |
| [_error_log.py](start/_error_log.py) | Append holds, skips and failures to the private study workbook. | [Steps 1–9 · error reporting](start/_study.py) |
| [_pairing_cohort.py](workflow/_pairing_cohort.py) | Replay date windows on a fixed inventory and prepare two study arms. | [Pairing study · selection](workflow/00_25_pairing_study.py) |
| [_paired_review.py](workflow/_paired_review.py) | Generate masked registration panels and score repeated ratings. | [Pairing study · review](workflow/00_25_pairing_study.py) |
| [_paired_connectivity.py](workflow/_paired_connectivity.py) | Verify paired exports and measure differences in connectivity before harmonization. | [Pairing study · evaluation](workflow/00_25_pairing_study.py) |
| [_pairing_figures.py](workflow/_pairing_figures.py) | Plot aggregate study results without individual trajectories. | [Pairing study · figures](workflow/00_25_pairing_study.py) |

## Runtime entry points

| File | Role | Used by |
|---|---|---|
| [mriqc_bootstrap.py](workflow/seed_runtime/mriqc_bootstrap.py) | Set MRIQC random seeds inside its container. | [Step 4B · MRIQC container entry](workflow/fixed_seed_v1/seed_policy.py) |
| [sitecustomize.py](workflow/seed_runtime/sitecustomize.py) | Set seeds at Python startup inside the MRIQC container. | [Step 4B · MRIQC child processes](workflow/fixed_seed_v1/seed_policy.py) |

[Test files and the methods they verify](tests/README.md) · [Archived source](provenance/README.md) · [Pinned atlas sources](../🔴05-postprocessing-XCP-D/code/atlas_bold/sources.lock.json)
