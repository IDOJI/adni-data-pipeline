# Step 5 · Scripts

| Origin<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [04_00_postprocess.py](04_00_postprocess.py) | **Default** · entry point | [Run XCP-D on verified fMRIPrep derivatives.](#script-04-00) |
| 🟡 | [_04_01_seeded_xcpd.py](xcpd_integrated_qc/_04_01_seeded_xcpd.py) | **Default** | [Apply the fixed-seed XCP-D profile.](#script-04-01) |
| 🟡 | [_04_02_run_xcpd.py](xcpd_integrated_qc/_04_02_run_xcpd.py) | **Default** | [Check run eligibility, run XCP-D and validate its outputs.](#script-04-02) |
| 🟡 | [_04_03_container_entry.py](xcpd_integrated_qc/_04_03_container_entry.py) | **Default** | [Check the input query inside the container before starting XCP-D.](#script-04-03) |
| 🟡 | [_04_05_qc_report.py](xcpd_integrated_qc/_04_05_qc_report.py) | **Default** | [Write HTML and JSON reports of each pair’s run-level QC.](#script-04-05) |
| 🟡 | [_04_06_offload_completed.py](xcpd_integrated_qc/_04_06_offload_completed.py) | **Default** | [Verify pair checksums for XCP-D and archive completed pairs on request.](#script-04-06) |
| 🟡 | [04_04_slurm_task.py](xcpd_integrated_qc/04_04_slurm_task.py) | As needed · Slurm | [Run one XCP-D task from a Slurm job array.](#script-04-04) |
| 🟡 | [_04_07_atlas_sources.py](atlas_bold/_04_07_atlas_sources.py) | As needed · Atlas extraction | [Install pinned atlas sources and verify downloaded atlas files.](#script-04-07) |
| 🟡 | [04_08_atlas_catalog.py](atlas_bold/04_08_atlas_catalog.py) | As needed · Atlas extraction | [Catalog installed atlases and their parcel labels.](#script-04-08) |
| 🟡 | [_04_09_atlas_inputs.py](atlas_bold/_04_09_atlas_inputs.py) | As needed · Atlas extraction | [Link raw BIDS runs to image IDs and map retained frames to acquisition times.](#script-04-09) |
| 🟡 | [_04_10_atlas_contracts.py](atlas_bold/_04_10_atlas_contracts.py) | As needed · Atlas extraction | [Read BIDS entities, compare image grids and validate repetition time.](#script-04-10) |
| 🟡 | [_04_11_extract_atlas_signals.py](atlas_bold/_04_11_extract_atlas_signals.py) | As needed · Atlas extraction | [Extract mean BOLD time series and coverage for each atlas parcel.](#script-04-11) |
| 🟡 | [04_12_diagnose_coverage.py](atlas_bold/04_12_diagnose_coverage.py) | As needed · Atlas extraction | [Compare parcel coverage with EPI and anatomical tissue masks.](#script-04-12) |
| 🟡 | [04_13_test_threads.py](reproducibility/04_13_test_threads.py) | As needed · Thread reproducibility | [Plan, run and assess trials across thread counts.](#script-04-13) |
| 🟡 | [04_14_priority.py](reproducibility/04_14_priority.py) | As needed · Thread reproducibility | [Reserve worker capacity for a thread-count experiment.](#script-04-14) |
| 🟡 | [_04_15_execute_thread_trials.py](reproducibility/_04_15_execute_thread_trials.py) | As needed · Thread reproducibility | [Execute isolated preprocessing and XCP-D trials at each thread setting.](#script-04-15) |
| 🟡 | [_04_16_compare_thread_trials.py](reproducibility/_04_16_compare_thread_trials.py) | As needed · Thread reproducibility | [Compare trial outputs against reference geometry and numerical tolerances.](#script-04-16) |

| Settings and dependencies | Use | Role |
|---|---|---|
| [xcpd_linc.seeded.example.json](xcpd_linc.seeded.example.json) | **Default** | Seeded XCP-D profile. |
| [xcpd_linc.example.json](xcpd_linc.example.json) | As needed | Standalone XCP-D configuration template. |
| [catalog.json](atlas_bold/catalog.json) · [sources.lock.json](atlas_bold/sources.lock.json) · [templateflow_payloads.json](atlas_bold/templateflow_payloads.json) | As needed | Atlas catalog, source pins and cache checksums. |
| [thread_reproducibility.example.json](thread_reproducibility.example.json) | As needed | Thread reproducibility trials. |

<a id="script-04-00"></a>

## [04_00_postprocess.py](04_00_postprocess.py)

Verified Step 4B derivatives → XCP-D results and QC.

<a id="script-04-01"></a>

## [_04_01_seeded_xcpd.py](xcpd_integrated_qc/_04_01_seeded_xcpd.py)

Run profile and handoff → Seeded XCP-D execution.

<a id="script-04-02"></a>

## [_04_02_run_xcpd.py](xcpd_integrated_qc/_04_02_run_xcpd.py)

Published pairs and profile → Validated runs and QC.

<a id="script-04-03"></a>

## [_04_03_container_entry.py](xcpd_integrated_qc/_04_03_container_entry.py)

Filtered run and input contract → XCP-D execution or hold.

<a id="script-04-05"></a>

## [_04_05_qc_report.py](xcpd_integrated_qc/_04_05_qc_report.py)

Validated run metrics → Quality report.

<a id="script-04-06"></a>

## [_04_06_offload_completed.py](xcpd_integrated_qc/_04_06_offload_completed.py)

Completed pair and destination → Verified archive.

<a id="script-04-04"></a>

## [04_04_slurm_task.py](xcpd_integrated_qc/04_04_slurm_task.py)

Array record and profile → One run attempt.

<a id="script-04-07"></a>

## [_04_07_atlas_sources.py](atlas_bold/_04_07_atlas_sources.py)

Atlas source pins → Installed atlas references.

<a id="script-04-08"></a>

## [04_08_atlas_catalog.py](atlas_bold/04_08_atlas_catalog.py)

Atlas source files → Atlas catalog.

<a id="script-04-09"></a>

## [_04_09_atlas_inputs.py](atlas_bold/_04_09_atlas_inputs.py)

BIDS entities and frame masks → Run and frame mapping.

<a id="script-04-10"></a>

## [_04_10_atlas_contracts.py](atlas_bold/_04_10_atlas_contracts.py)

Atlas and BOLD headers → Geometry and timing checks.

<a id="script-04-11"></a>

## [_04_11_extract_atlas_signals.py](atlas_bold/_04_11_extract_atlas_signals.py)

Aligned BOLD and atlas → ROI time series and coverage.

<a id="script-04-12"></a>

## [04_12_diagnose_coverage.py](atlas_bold/04_12_diagnose_coverage.py)

Masks, atlas and BOLD → Coverage diagnostics.

<a id="script-04-13"></a>

## [04_13_test_threads.py](reproducibility/04_13_test_threads.py)

Frozen profiles and trial plan → Reproducibility report.

<a id="script-04-14"></a>

## [04_14_priority.py](reproducibility/04_14_priority.py)

Experiment and active jobs → Capacity decision.

<a id="script-04-15"></a>

## [_04_15_execute_thread_trials.py](reproducibility/_04_15_execute_thread_trials.py)

Trial plan and source images → Isolated trial outputs.

<a id="script-04-16"></a>

## [_04_16_compare_thread_trials.py](reproducibility/_04_16_compare_thread_trials.py)

Reference and trial outputs → Numerical comparison.
