# 04.00 · XCP-D postprocessing scripts

[Run XCP-D](../README.md) · <a id="input"></a>[Input paths](../README.md#input) · <a id="processing-order"></a>[Processing order](../README.md#processing-order)

Add `--dry-run` to preview available slots and the limiting resource. Cap this run with `--max-cpus`, `--max-memory-gib` or `--max-jobs`. The scheduler measures the first eligible acquisition and rechecks CPU, memory and free space before starting another.

## Scripts

Rows 04.07–04.12 cover optional atlas analyses. Rows 04.13–04.16 cover thread reproducibility experiments.

<!-- scripts -->
| Order | Code | Task | Input | Output |
|---|---|---|---|---|
| 04.00 | [04_00_postprocess.py](../code/04_00_postprocess.py) | Run XCP-D on completed fMRIPrep derivatives. | Verified 03 handoff | XCP-D results and QC |
| 04.01 | [04_01_seeded_xcpd.py](../code/xcpd_integrated_qc/04_01_seeded_xcpd.py) | Apply the fixed-seed XCP-D profile. | Run profile and handoff | Seeded XCP-D execution |
| 04.02 | [04_02_run_xcpd.py](../code/xcpd_integrated_qc/04_02_run_xcpd.py) | Check inputs, run XCP-D and collect outputs. | Published pairs and profile | Validated runs and QC |
| 04.03 | [04_03_container_entry.py](../code/xcpd_integrated_qc/04_03_container_entry.py) | Validate input queries and start the container CLI. | Filtered run and input contract | XCP-D execution or hold |
| 04.04 | [04_04_slurm_task.py](../code/xcpd_integrated_qc/04_04_slurm_task.py) | Run one XCP-D Slurm array task. | Array record and profile | One run attempt |
| 04.05 | [04_05_qc_report.py](../code/xcpd_integrated_qc/04_05_qc_report.py) | Build individual XCP-D quality reports. | Validated run metrics | Quality report |
| 04.06 | [04_06_offload_completed.py](../code/xcpd_integrated_qc/04_06_offload_completed.py) | Transfer verified completed pairs to external storage. | Completed pair and destination | Verified archive |
| 04.07 | [04_07_atlas_sources.py](../code/atlas_bold/04_07_atlas_sources.py) | Install and verify optional atlas sources. | Atlas source pins | Installed atlas references |
| 04.08 | [04_08_atlas_catalog.py](../code/atlas_bold/04_08_atlas_catalog.py) | Catalog the installed atlas files. | Atlas source files | Atlas catalog |
| 04.09 | [04_09_atlas_inputs.py](../code/atlas_bold/04_09_atlas_inputs.py) | Map acquisition frames and BIDS identities. | BIDS entities and frame masks | Run and frame mapping |
| 04.10 | [04_10_atlas_contracts.py](../code/atlas_bold/04_10_atlas_contracts.py) | Check atlas space, grid and repetition time. | Atlas and BOLD headers | Geometry and timing checks |
| 04.11 | [04_11_extract_atlas_signals.py](../code/atlas_bold/04_11_extract_atlas_signals.py) | Extract parcel time series from aligned BOLD images. | Aligned BOLD and atlas | ROI time series and coverage |
| 04.12 | [04_12_diagnose_coverage.py](../code/atlas_bold/04_12_diagnose_coverage.py) | Compare atlas coverage with tissue and EPI support. | Masks, atlas and BOLD | Coverage diagnostics |
| 04.13 | [04_13_test_threads.py](../code/reproducibility/04_13_test_threads.py) | Plan and assess reproducibility across thread settings. | Frozen profiles and trial plan | Reproducibility report |
| 04.14 | [04_14_priority.py](../code/reproducibility/04_14_priority.py) | Reserve capacity for a reproducibility experiment. | Experiment and active jobs | Capacity decision |
| 04.15 | [04_15_execute_thread_trials.py](../code/reproducibility/04_15_execute_thread_trials.py) | Run isolated preprocessing and XCP-D trials. | Trial plan and source images | Isolated trial outputs |
| 04.16 | [04_16_compare_thread_trials.py](../code/reproducibility/04_16_compare_thread_trials.py) | Compare output geometry and numerical tolerances. | Reference and trial outputs | Numerical comparison |
<!-- /scripts -->

[All stage guides](./)
