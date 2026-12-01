# 🟥 04 · Postprocessing code

## 🟩 Scripts

[Atlas analyses](atlas_bold/) (04.07–04.12) and [thread reproducibility trials](reproducibility/) (04.13–04.16) are optional.

| Script | Role |
|---|---|
| [04_00_postprocess.py](04_00_postprocess.py) | Run XCP-D on verified fMRIPrep derivatives. |
| [04_01_seeded_xcpd.py](xcpd_integrated_qc/04_01_seeded_xcpd.py) | Apply the fixed-seed XCP-D profile. |
| [04_02_run_xcpd.py](xcpd_integrated_qc/04_02_run_xcpd.py) | Check run eligibility, run XCP-D and validate its outputs. |
| [04_03_container_entry.py](xcpd_integrated_qc/04_03_container_entry.py) | Check the input query inside the container before starting XCP-D. |
| [04_04_slurm_task.py](xcpd_integrated_qc/04_04_slurm_task.py) | Run one XCP-D task from a Slurm job array. |
| [04_05_qc_report.py](xcpd_integrated_qc/04_05_qc_report.py) | Write HTML and JSON reports of each pair’s run-level QC. |
| [04_06_offload_completed.py](xcpd_integrated_qc/04_06_offload_completed.py) | Move completed pairs to external storage after checksum verification. |
| [04_07_atlas_sources.py](atlas_bold/04_07_atlas_sources.py) | Install pinned atlas sources and verify downloaded atlas files. |
| [04_08_atlas_catalog.py](atlas_bold/04_08_atlas_catalog.py) | Catalog installed atlases and their parcel labels. |
| [04_09_atlas_inputs.py](atlas_bold/04_09_atlas_inputs.py) | Link raw BIDS runs to image IDs and map retained frames to acquisition times. |
| [04_10_atlas_contracts.py](atlas_bold/04_10_atlas_contracts.py) | Read BIDS entities, compare image grids and validate repetition time. |
| [04_11_extract_atlas_signals.py](atlas_bold/04_11_extract_atlas_signals.py) | Extract mean BOLD time series and coverage for each atlas parcel. |
| [04_12_diagnose_coverage.py](atlas_bold/04_12_diagnose_coverage.py) | Compare parcel coverage with EPI and anatomical tissue masks. |
| [04_13_test_threads.py](reproducibility/04_13_test_threads.py) | Plan, run and assess trials across thread counts. |
| [04_14_priority.py](reproducibility/04_14_priority.py) | Reserve worker capacity for a thread-count experiment. |
| [04_15_execute_thread_trials.py](reproducibility/04_15_execute_thread_trials.py) | Execute isolated preprocessing and XCP-D trials at each thread setting. |
| [04_16_compare_thread_trials.py](reproducibility/04_16_compare_thread_trials.py) | Compare trial outputs against reference geometry and numerical tolerances. |

[Run postprocessing](../README.md#run-postprocessing) · [Script inputs and outputs](../docs/04_00_postprocess.md)
