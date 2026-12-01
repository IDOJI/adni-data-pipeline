# 🟥 Postprocessing code relationships

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project · Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

## 🟩 XCP-D

The stage command uses Docker. A separately launched Slurm task shares its backend. The backend uses 04_06 to verify pairs.

| Script | Role | Output |
|---|---|---|
| <a id="script-04-00"></a>[04_00](../code/04_00_postprocess.py) | Run XCP-D on verified fMRIPrep derivatives. | XCP-D results and QC |
| <a id="script-04-01"></a>[04_01](../code/xcpd_integrated_qc/04_01_seeded_xcpd.py) | Apply the fixed-seed XCP-D profile. | Seeded XCP-D execution |
| <a id="script-04-02"></a>[04_02](../code/xcpd_integrated_qc/04_02_run_xcpd.py) | Check run eligibility, run XCP-D and validate its outputs. | Validated runs and QC |
| <a id="script-04-03"></a>[04_03](../code/xcpd_integrated_qc/04_03_container_entry.py) | Check the input query inside the container before starting XCP-D. | XCP-D execution or hold |
| <a id="script-04-04"></a>[04_04](../code/xcpd_integrated_qc/04_04_slurm_task.py) | Run one XCP-D task from a Slurm job array. | One run attempt |
| <a id="script-04-05"></a>[04_05](../code/xcpd_integrated_qc/04_05_qc_report.py) | Write HTML and JSON reports of each pair’s run-level QC. | Quality report |
| <a id="script-04-06"></a>[04_06](../code/xcpd_integrated_qc/04_06_offload_completed.py) | Move completed pairs to external storage after checksum verification. | Verified archive |

[![The postprocessing entry reaches the XCP-D backend through the imaging dispatcher and seeded runner. The backend checks pairs, launches the container and writes QC reports.](../../../.github/diagrams/04_00_code_xcpd.png)](../../../.github/diagrams/04_00_code_xcpd.png)

[Mermaid source](../../../.github/diagrams/04_00_code_xcpd.mmd) · [Dispatcher](../../03-preprocessing/code/sessionwise_preprocessing/03_01_imaging.py) · [Shared coordinator](../../support/start/support/imaging.py)

## 🟩 Optional atlas analysis

Atlas extraction uses a catalog, frame mappings and spatial checks. The coverage diagnostic reads the extraction results.

| Script | Role | Output |
|---|---|---|
| <a id="script-04-07"></a>[04_07](../code/atlas_bold/04_07_atlas_sources.py) | Install pinned atlas sources and verify downloaded atlas files. | Installed atlas references |
| <a id="script-04-08"></a>[04_08](../code/atlas_bold/04_08_atlas_catalog.py) | Catalog installed atlases and their parcel labels. | Atlas catalog |
| <a id="script-04-09"></a>[04_09](../code/atlas_bold/04_09_atlas_inputs.py) | Link raw BIDS runs to image IDs and map retained frames to acquisition times. | Run and frame mapping |
| <a id="script-04-10"></a>[04_10](../code/atlas_bold/04_10_atlas_contracts.py) | Read BIDS entities, compare image grids and validate repetition time. | Geometry and timing checks |
| <a id="script-04-11"></a>[04_11](../code/atlas_bold/04_11_extract_atlas_signals.py) | Extract mean BOLD time series and coverage for each atlas parcel. | ROI time series and coverage |
| <a id="script-04-12"></a>[04_12](../code/atlas_bold/04_12_diagnose_coverage.py) | Compare parcel coverage with EPI and anatomical tissue masks. | Coverage diagnostics |

[![Atlas extraction uses the catalog, optional frame and run mappings, and shared spatial checks. The coverage diagnostic reads the extraction results.](../../../.github/diagrams/04_00_code_atlas.png)](../../../.github/diagrams/04_00_code_atlas.png)

[Mermaid source](../../../.github/diagrams/04_00_code_atlas.mmd) · [Atlas code](../code/atlas_bold/)

## 🟩 Optional thread trials

The trial runner compares thread settings. A priority wrapper can launch a frozen copy of the runner.

| Script | Role | Output |
|---|---|---|
| <a id="script-04-13"></a>[04_13](../code/reproducibility/04_13_test_threads.py) | Plan, run and assess trials across thread counts. | Reproducibility report |
| <a id="script-04-14"></a>[04_14](../code/reproducibility/04_14_priority.py) | Reserve worker capacity for a thread-count experiment. | Capacity decision |
| <a id="script-04-15"></a>[04_15](../code/reproducibility/04_15_execute_thread_trials.py) | Execute isolated preprocessing and XCP-D trials at each thread setting. | Isolated trial outputs |
| <a id="script-04-16"></a>[04_16](../code/reproducibility/04_16_compare_thread_trials.py) | Compare trial outputs against reference geometry and numerical tolerances. | Numerical comparison |

[![The trial runner executes and compares thread settings. A priority wrapper can launch a frozen copy of the runner.](../../../.github/diagrams/04_00_code_threads.png)](../../../.github/diagrams/04_00_code_threads.png)

[Mermaid source](../../../.github/diagrams/04_00_code_threads.mmd) · [Thread trial code](../code/reproducibility/)

[Code index](../code/README.md) · [Run postprocessing](../README.md#run-postprocessing) · [Script inputs and outputs](04_00_postprocess.md)
