| Origin<br>🟢 statMIND<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [04_00_postprocess.py](04_00_postprocess.py) | **Default** · entry point | [Run XCP-D on verified fMRIPrep derivatives.](../docs/04_00_postprocess.md#script-04-00) |
| 🟡 | [04_01_seeded_xcpd.py](xcpd_integrated_qc/04_01_seeded_xcpd.py) | **Default** | [Apply the fixed-seed XCP-D profile.](../docs/04_00_postprocess.md#script-04-01) |
| 🟡 | [04_02_run_xcpd.py](xcpd_integrated_qc/04_02_run_xcpd.py) | **Default** | [Check run eligibility, run XCP-D and validate its outputs.](../docs/04_00_postprocess.md#script-04-02) |
| 🟡 | [04_03_container_entry.py](xcpd_integrated_qc/04_03_container_entry.py) | **Default** | [Check the input query inside the container before starting XCP-D.](../docs/04_00_postprocess.md#script-04-03) |
| 🟡 | [04_05_qc_report.py](xcpd_integrated_qc/04_05_qc_report.py) | **Default** | [Write HTML and JSON reports of each pair’s run-level QC.](../docs/04_00_postprocess.md#script-04-05) |
| 🟡 | [04_06_offload_completed.py](xcpd_integrated_qc/04_06_offload_completed.py) | **Default** | [Verify pair checksums for XCP-D and archive completed pairs on request.](../docs/04_00_postprocess.md#script-04-06) |
| 🟡 | [04_04_slurm_task.py](xcpd_integrated_qc/04_04_slurm_task.py) | As needed · Slurm | [Run one XCP-D task from a Slurm job array.](../docs/04_00_postprocess.md#script-04-04) |
| 🟡 | [04_07_atlas_sources.py](atlas_bold/04_07_atlas_sources.py) | As needed · Atlas extraction | [Install pinned atlas sources and verify downloaded atlas files.](../docs/04_00_postprocess.md#script-04-07) |
| 🟡 | [04_08_atlas_catalog.py](atlas_bold/04_08_atlas_catalog.py) | As needed · Atlas extraction | [Catalog installed atlases and their parcel labels.](../docs/04_00_postprocess.md#script-04-08) |
| 🟡 | [04_09_atlas_inputs.py](atlas_bold/04_09_atlas_inputs.py) | As needed · Atlas extraction | [Link raw BIDS runs to image IDs and map retained frames to acquisition times.](../docs/04_00_postprocess.md#script-04-09) |
| 🟡 | [04_10_atlas_contracts.py](atlas_bold/04_10_atlas_contracts.py) | As needed · Atlas extraction | [Read BIDS entities, compare image grids and validate repetition time.](../docs/04_00_postprocess.md#script-04-10) |
| 🟡 | [04_11_extract_atlas_signals.py](atlas_bold/04_11_extract_atlas_signals.py) | As needed · Atlas extraction | [Extract mean BOLD time series and coverage for each atlas parcel.](../docs/04_00_postprocess.md#script-04-11) |
| 🟡 | [04_12_diagnose_coverage.py](atlas_bold/04_12_diagnose_coverage.py) | As needed · Atlas extraction | [Compare parcel coverage with EPI and anatomical tissue masks.](../docs/04_00_postprocess.md#script-04-12) |
| 🟡 | [04_13_test_threads.py](reproducibility/04_13_test_threads.py) | As needed · Thread reproducibility | [Plan, run and assess trials across thread counts.](../docs/04_00_postprocess.md#script-04-13) |
| 🟡 | [04_14_priority.py](reproducibility/04_14_priority.py) | As needed · Thread reproducibility | [Reserve worker capacity for a thread-count experiment.](../docs/04_00_postprocess.md#script-04-14) |
| 🟡 | [04_15_execute_thread_trials.py](reproducibility/04_15_execute_thread_trials.py) | As needed · Thread reproducibility | [Execute isolated preprocessing and XCP-D trials at each thread setting.](../docs/04_00_postprocess.md#script-04-15) |
| 🟡 | [04_16_compare_thread_trials.py](reproducibility/04_16_compare_thread_trials.py) | As needed · Thread reproducibility | [Compare trial outputs against reference geometry and numerical tolerances.](../docs/04_00_postprocess.md#script-04-16) |

| Settings and dependencies | Use | Role |
|---|---|---|
| [xcpd_linc.seeded.example.json](xcpd_linc.seeded.example.json) | **Default** | Seeded XCP-D profile. |
| [xcpd_linc.example.json](xcpd_linc.example.json) | As needed | Standalone XCP-D configuration template. |
| [catalog.json](atlas_bold/catalog.json) · [sources.lock.json](atlas_bold/sources.lock.json) · [templateflow_payloads.json](atlas_bold/templateflow_payloads.json) | As needed | Atlas catalog, source pins and cache checksums. |
| [thread_reproducibility.example.json](thread_reproducibility.example.json) | As needed | Thread reproducibility trials. |
