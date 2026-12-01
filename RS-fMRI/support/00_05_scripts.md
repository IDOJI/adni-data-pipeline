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

## Shared modules

| File | Role | Used by |
|---|---|---|
| [_shared.py](pipeline/_shared.py) | Read tables, hash inputs and verify output bundles. | [01–07 · study methods](../02-bids/code/02_03_convert_dicom.py) |
| [scanner_evidence.py](pipeline/scanner_evidence.py) | Normalize and compare scanner metadata. | [01–02 · scan identity](../02-bids/code/bids_identity/02_20_bind_images.py) |
| [\_\_init\_\_.py](pipeline/utils/__init__.py) | Expose the protocol utilities package. | [02 · Philips slice timing](../02-bids/code/02_04_insert_philips_slicetiming.py) |
| [study.py](start/support/study.py) | Parse study paths and lock stage outputs. | [01–07 · study commands](../02-bids/code/02_00_prepare_bids.py) |
| [imaging_resources.py](workflow/imaging_resources.py) | Measure Docker, host and filesystem limits. | [03–04 · resource planning](workflow/imaging_scheduler.py) |
| [imaging_scheduler.py](workflow/imaging_scheduler.py) | Reserve capacity and admit independent acquisitions. | [03–04 · acquisition scheduling](start/support/imaging.py) |
| [compute_slots.py](workflow/compute_slots.py) | Count occupied participant slots for the legacy queue. | [03–04 · legacy queue](workflow/00_07_queue_service.py) |
| [duration_display.py](workflow/duration_display.py) | Format durations for execution reports. | [03–04 · timing reports](workflow/00_12_processing_time.py) |
| [protocol_source.py](workflow/protocol_source.py) | Verify source identity, upstream attribution and Git pins. | [Setup · source checks](workflow/00_03_inspect_pipeline.py) |
| [seed_policy.py](workflow/seed_policy.py) | Map numbered runners to historical seed receipt paths. | [03–04 · seeded execution](../03-preprocessing/code/sessionwise_preprocessing/03_03_run_seeded_session.py) |
| [fixed_seed_v1/seed_policy.py](workflow/fixed_seed_v1/seed_policy.py) | Freeze seed settings and build seeded container commands. | [03–04 · fixed-seed implementation](workflow/seed_policy.py) |
| [source_review.py](workflow/source_review.py) | Read and apply documented source-review exclusions. | [03–05 · source review](workflow/00_20_source_review_metrics.py) |

## Runtime and compatibility entry points

| File | Role | Used by |
|---|---|---|
| [setup.py](setup.py) | Provide the historical setup command and Python interface. | [Setup · compatibility](00_00_setup.py) |
| [imaging.py](start/support/imaging.py) | Schedule verified pairs, run isolated workers and publish handoffs. | [03–04, 06 · imaging dispatcher](../03-preprocessing/code/sessionwise_preprocessing/03_01_imaging.py) |
| [mriqc_bootstrap.py](workflow/seed_runtime/mriqc_bootstrap.py) | Set MRIQC random seeds inside its container. | [03 · MRIQC container entry](workflow/fixed_seed_v1/seed_policy.py) |
| [sitecustomize.py](workflow/seed_runtime/sitecustomize.py) | Set seeds at Python startup inside the MRIQC container. | [03 · MRIQC child processes](workflow/fixed_seed_v1/seed_policy.py) |

[Test files and the methods they verify](tests/README.md) · [Archived source](provenance/README.md) · [Pinned atlas sources](../04-postprocessing/code/atlas_bold/sources.lock.json)
