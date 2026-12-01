# 🟥 04 · Postprocessing code

## 🟩 Code relationships

### 🟨 XCP-D

The stage command uses Docker. A separately launched Slurm task shares its backend. For `04_06`, the backend calls only the pair-verification function.

[![The postprocessing entry reaches the XCP-D backend through the imaging dispatcher and seeded runner. The backend checks pairs, launches the container and writes QC reports.](../../../.github/diagrams/04_00_code_xcpd.png)](../../../.github/diagrams/04_00_code_xcpd.png)

[Mermaid source](../../../.github/diagrams/04_00_code_xcpd.mmd) · [Dispatcher](../../03-preprocessing/code/sessionwise_preprocessing/03_01_imaging.py) · [Shared coordinator](../../support/start/support/imaging.py)

### 🟨 Optional atlas analysis

Solid arrows show helper calls. Dotted arrows show files passed between commands.

[![Atlas extraction uses the catalog, optional frame and run mappings, and shared spatial checks. The coverage diagnostic reads the extraction results.](../../../.github/diagrams/04_00_code_atlas.png)](../../../.github/diagrams/04_00_code_atlas.png)

[Mermaid source](../../../.github/diagrams/04_00_code_atlas.mmd) · [Atlas code](atlas_bold/)

### 🟨 Optional thread trials

[![The trial runner executes and compares thread settings. A priority wrapper can launch a frozen copy of the runner.](../../../.github/diagrams/04_00_code_threads.png)](../../../.github/diagrams/04_00_code_threads.png)

[Mermaid source](../../../.github/diagrams/04_00_code_threads.mmd) · [Thread trial code](reproducibility/)

## 🟩 Scripts

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project

| Origin | Script | Role |
|:---:|---|---|
| 🟡 | [04_00_postprocess.py](04_00_postprocess.py) | Run XCP-D on verified fMRIPrep derivatives. |
| 🟡 | [04_01_seeded_xcpd.py](xcpd_integrated_qc/04_01_seeded_xcpd.py) | Apply the fixed-seed XCP-D profile. |
| 🟡 | [04_02_run_xcpd.py](xcpd_integrated_qc/04_02_run_xcpd.py) | Check run eligibility, run XCP-D and validate its outputs. |
| 🟡 | [04_03_container_entry.py](xcpd_integrated_qc/04_03_container_entry.py) | Check the input query inside the container before starting XCP-D. |
| 🟡 | [04_04_slurm_task.py](xcpd_integrated_qc/04_04_slurm_task.py) | Run one XCP-D task from a Slurm job array. |
| 🟡 | [04_05_qc_report.py](xcpd_integrated_qc/04_05_qc_report.py) | Write HTML and JSON reports of each pair’s run-level QC. |
| 🟡 | [04_06_offload_completed.py](xcpd_integrated_qc/04_06_offload_completed.py) | Move completed pairs to external storage after checksum verification. |
| 🟡 | [04_07_atlas_sources.py](atlas_bold/04_07_atlas_sources.py) | Install pinned atlas sources and verify downloaded atlas files. |
| 🟡 | [04_08_atlas_catalog.py](atlas_bold/04_08_atlas_catalog.py) | Catalog installed atlases and their parcel labels. |
| 🟡 | [04_09_atlas_inputs.py](atlas_bold/04_09_atlas_inputs.py) | Link raw BIDS runs to image IDs and map retained frames to acquisition times. |
| 🟡 | [04_10_atlas_contracts.py](atlas_bold/04_10_atlas_contracts.py) | Read BIDS entities, compare image grids and validate repetition time. |
| 🟡 | [04_11_extract_atlas_signals.py](atlas_bold/04_11_extract_atlas_signals.py) | Extract mean BOLD time series and coverage for each atlas parcel. |
| 🟡 | [04_12_diagnose_coverage.py](atlas_bold/04_12_diagnose_coverage.py) | Compare parcel coverage with EPI and anatomical tissue masks. |
| 🟡 | [04_13_test_threads.py](reproducibility/04_13_test_threads.py) | Plan, run and assess trials across thread counts. |
| 🟡 | [04_14_priority.py](reproducibility/04_14_priority.py) | Reserve worker capacity for a thread-count experiment. |
| 🟡 | [04_15_execute_thread_trials.py](reproducibility/04_15_execute_thread_trials.py) | Execute isolated preprocessing and XCP-D trials at each thread setting. |
| 🟡 | [04_16_compare_thread_trials.py](reproducibility/04_16_compare_thread_trials.py) | Compare trial outputs against reference geometry and numerical tolerances. |

[Run postprocessing](../README.md#run-postprocessing) · [Script inputs and outputs](../docs/04_00_postprocess.md)
