# Shared utilities scripts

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
