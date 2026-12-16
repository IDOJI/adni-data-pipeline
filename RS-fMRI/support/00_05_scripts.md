# Shared utilities

| Code | Purpose |
|---|---|
| [00_00_setup.py](00_00_setup.py) | Install historical command paths in a checkout. |
| [00_01_env_setup.sh](pipeline/00_01_env_setup.sh) | Prepare the protocol environment. |
| [00_02_config_tools.py](pipeline/utils/00_02_config_tools.py) | Read the protocol configuration from shell or Python. |
| [00_03_inspect_pipeline.py](workflow/00_03_inspect_pipeline.py) | Check the installation and inspect protocol commands. |
| [00_04_local_batch_seeded.py](workflow/00_04_local_batch_seeded.py) | Launch fixed-seed batch processing. |
| [00_05_local_batch.py](workflow/00_05_local_batch.py) | Schedule verified imaging pairs on one host. |
| [00_06_rolling.py](workflow/00_06_rolling.py) | Maintain a bounded participant queue. |
| [00_07_queue_service.py](workflow/00_07_queue_service.py) | Run the preprocessing queue controller. |
| [00_08_verified_batch_feed.py](workflow/00_08_verified_batch_feed.py) | Admit new pairs after verified archival. |
| [00_09_source_archive_gate.py](workflow/00_09_source_archive_gate.py) | Verify source archives before admitting pairs. |
| [00_10_cpu_budget.py](workflow/00_10_cpu_budget.py) | Enforce the shared CPU budget. |
| [00_11_processing_timing.py](workflow/00_11_processing_timing.py) | Record task durations from Docker events. |
| [00_12_processing_time.py](workflow/00_12_processing_time.py) | Read stage durations from execution records. |
| [00_13_capture_exits.py](workflow/00_13_capture_exits.py) | Capture container exit records during a handoff. |
| [00_14_queue_watchdog.py](workflow/00_14_queue_watchdog.py) | Restart a stale queue controller. |
| [00_15_recovery_runner.py](workflow/00_15_recovery_runner.py) | Resume work from a frozen preprocessing profile. |
| [00_16_runtime_relocation.py](workflow/00_16_runtime_relocation.py) | Move an idle runtime and preserve recorded paths. |
| [00_17_independent_repository.py](workflow/00_17_independent_repository.py) | Drain an old cohort before switching source roots. |
| [00_18_live_services.py](workflow/00_18_live_services.py) | Manage compatibility services for existing studies. |
| [00_19_iqm_seeded.py](workflow/00_19_iqm_seeded.py) | Fit fixed-seed cohort imaging quality models. |
| [00_20_source_review_metrics.py](workflow/00_20_source_review_metrics.py) | Apply reviewed exclusions to archived metrics. |
| [00_21_run_synthetic_example.py](reproducibility/00_21_run_synthetic_example.py) | Run the software integration example. |
| [00_22_run_public_example.py](reproducibility/00_22_run_public_example.py) | Prepare or process the bundled public sample. |
| [00_23_compare_outputs.py](reproducibility/00_23_compare_outputs.py) | Compare numerical outputs and identity evidence. |
| [00_24_run_pairing_example.py](reproducibility/00_24_run_pairing_example.py) | Verify synthetic same-day, cross-date and tied T1w choices through BIDS binding. |
| [00_25_pairing_study.py](workflow/00_25_pairing_study.py) | Compare selection policies, plan and verify paired inputs, prepare review panels, assess FC and generate study reports. |
| [00_26_archive.py](workflow/00_26_archive.py) | Pack participant ZIPs, verify a transfer and merge batches before joint imaging review. |

## Shared modules

| File | Role | Used by |
|---|---|---|
| [_shared.py](pipeline/_shared.py) | Read tables, hash inputs and verify output bundles. | [Steps 1–8 · study methods](../03-bids/code/02_03_convert_dicom.py) |
| [scanner_evidence.py](pipeline/scanner_evidence.py) | Normalize and compare scanner metadata. | [Steps 1–3 · scan identity](../03-bids/code/bids_identity/02_20_bind_images.py) |
| [\_\_init\_\_.py](pipeline/utils/__init__.py) | Expose the protocol utilities package. | [Step 3 · Philips slice timing](../03-bids/code/02_04_insert_philips_slicetiming.py) |
| [study.py](start/support/study.py) | Parse study paths and lock stage outputs. | [Steps 1–8 · study commands](../03-bids/code/02_00_prepare_bids.py) |
| [imaging_resources.py](workflow/imaging_resources.py) | Measure Docker, host and filesystem limits. | [Steps 4–5 · resource planning](workflow/imaging_scheduler.py) |
| [study_archive.py](workflow/study_archive.py) | Discover current and legacy study files by participant. | [Archive commands](workflow/00_26_archive.py) |
| [archive_files.py](workflow/archive_files.py) | Stream and verify ZIP64 payloads. | [Archive commands](workflow/00_26_archive.py) |
| [archive_merge.py](workflow/archive_merge.py) | Check identities and rebuild the BIDS cohort. | [Archive commands](workflow/00_26_archive.py) |
| [archive_review.py](workflow/archive_review.py) | Verify relocated evidence for joint imaging review. | [Step 7](../07-quality-control/README.md) |
| [imaging_scheduler.py](workflow/imaging_scheduler.py) | Reserve capacity and admit independent acquisitions. | [Steps 4–5 · acquisition scheduling](start/support/imaging.py) |
| [compute_slots.py](workflow/compute_slots.py) | Count occupied participant slots for the legacy queue. | [Steps 4–5 · legacy queue](workflow/00_07_queue_service.py) |
| [duration_display.py](workflow/duration_display.py) | Format durations for execution reports. | [Steps 4–5 · timing reports](workflow/00_12_processing_time.py) |
| [protocol_source.py](workflow/protocol_source.py) | Verify source identity, upstream attribution and Git pins. | [Setup · source checks](workflow/00_03_inspect_pipeline.py) |
| [seed_policy.py](workflow/seed_policy.py) | Map numbered runners to historical seed receipt paths. | [Steps 4–5 · seeded execution](../04-preprocessing/code/sessionwise_preprocessing/03_03_run_seeded_session.py) |
| [fixed_seed_v1/seed_policy.py](workflow/fixed_seed_v1/seed_policy.py) | Freeze seed settings and build seeded container commands. | [Steps 4–5 · fixed-seed implementation](workflow/seed_policy.py) |
| [source_review.py](workflow/source_review.py) | Read and apply documented source-review exclusions. | [Steps 4–6 · source review](workflow/00_20_source_review_metrics.py) |
| [session_mapping.py](pipeline/session_mapping.py) | Verify session labels, Image IDs and dates against the selected pairs. | [Steps 6–8 · session checks](../06-export/code/05_01_analysis_tables.py) |
| [derivatives.py](start/support/derivatives.py) | Publish verified session outputs as a cohort dataset. | [Steps 4–5 · derivative publication](start/support/imaging.py) |
| [error_log.py](start/support/error_log.py) | Append holds, skips and failures to the private study workbook. | [Steps 1–8 · error reporting](start/support/study.py) |
| [pairing_cohort.py](workflow/pairing_cohort.py) | Replay date windows on a fixed inventory and prepare two study arms. | [Pairing study · selection](workflow/00_25_pairing_study.py) |
| [paired_review.py](workflow/paired_review.py) | Generate masked registration panels and score repeated ratings. | [Pairing study · review](workflow/00_25_pairing_study.py) |
| [paired_connectivity.py](workflow/paired_connectivity.py) | Verify paired exports and measure differences in connectivity before harmonization. | [Pairing study · evaluation](workflow/00_25_pairing_study.py) |
| [pairing_figures.py](workflow/pairing_figures.py) | Plot aggregate study results without individual trajectories. | [Pairing study · figures](workflow/00_25_pairing_study.py) |

## Runtime and compatibility entry points

| File | Role | Used by |
|---|---|---|
| [setup.py](setup.py) | Provide the historical setup command and Python interface. | [Setup · compatibility](00_00_setup.py) |
| [imaging.py](start/support/imaging.py) | Schedule verified pairs, run isolated workers and publish handoffs. | [Steps 4–5, 7 · imaging dispatcher](../04-preprocessing/code/sessionwise_preprocessing/03_01_imaging.py) |
| [mriqc_bootstrap.py](workflow/seed_runtime/mriqc_bootstrap.py) | Set MRIQC random seeds inside its container. | [Step 4 · MRIQC container entry](workflow/fixed_seed_v1/seed_policy.py) |
| [sitecustomize.py](workflow/seed_runtime/sitecustomize.py) | Set seeds at Python startup inside the MRIQC container. | [Step 4 · MRIQC child processes](workflow/fixed_seed_v1/seed_policy.py) |

[Test files and the methods they verify](tests/README.md) · [Archived source](provenance/README.md) · [Pinned atlas sources](../05-postprocessing/code/atlas_bold/sources.lock.json)
