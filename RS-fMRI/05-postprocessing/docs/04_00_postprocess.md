# 04.00 · XCP-D postprocessing scripts

[Run postprocessing and find the results](../README.md#run).

<a id="input"></a><a id="input-paths"></a>

## 🟩 Input paths

The BIDS path identifies the study. Step 5 checks the Step 4 handoff and mounts the complete `derivatives/fmriprep/` dataset read-only at `/input`. Each job selects its recorded subject, session and BOLD run. After validation, the session’s outputs are available in `derivatives/xcp_d/`. The per-attempt archive records the inputs, container invocation, QC and output hashes.

```text
study/
├── derivatives/
│   ├── fmriprep/
│   │   ├── dataset_description.json
│   │   ├── sub-999S9999.html
│   │   └── sub-999S9999/ses-EPII901T1I902/func/
│   └── xcp_d/
│       ├── dataset_description.json
│       ├── sub-999S9999.html
│       └── sub-999S9999/ses-EPII901T1I902/func/
├── work/xcp_d/
└── 03-imaging/processed-pairs.json
```

Each participant report links to the individual session reports. Historical studies continue using the fMRIPrep and XCP-D locations recorded with the completed pairs.

<a id="processing-order"></a>

## 🟩 Processing order

[![Runs that pass motion and duration checks proceed to denoising, censoring, regional measures and connectivity.](../../../.github/diagrams/04_00_postprocessing.png)](../../../.github/diagrams/04_00_postprocessing.png)

[Mermaid source](../../../.github/diagrams/04_00_postprocessing.mmd)

The study profile uses an FD threshold of 0.3 mm and requires 240 seconds of retained data. Step 7 records final cohort inclusion. [XCP-D 26.2.0 methods](https://xcp-d.readthedocs.io/en/26.2.0/workflows.html)

Add `--dry-run` to preview available slots and the limiting resource. Cap this run with `--max-cpus`, `--max-memory-gib` or `--max-jobs`. The scheduler measures the first eligible acquisition and rechecks CPU, memory and free space before starting another.

New studies divide available CPU capacity evenly across planned workers. The scheduler reserves memory headroom and respects resource reservations. One thread per process preserves the fixed-seed profile. Completed studies can be [packed for cohort review](../../README.md#archive-commands) after all writers have stopped.

<a id="scripts"></a>

## 🟩 Scripts

Rows 04.07–04.12 cover optional atlas analyses. Rows 04.13–04.16 cover thread reproducibility experiments.

<!-- scripts -->
| Order | Code | Task | Input | Output |
|---|---|---|---|---|
| 04.00 | <a id="script-04-00"></a>[04_00_postprocess.py](../code/04_00_postprocess.py) | Run XCP-D on verified fMRIPrep derivatives. | Verified 03 handoff | XCP-D results and QC |
| 04.01 | <a id="script-04-01"></a>[04_01_seeded_xcpd.py](../code/xcpd_integrated_qc/04_01_seeded_xcpd.py) | Apply the fixed-seed XCP-D profile. | Run profile and handoff | Seeded XCP-D execution |
| 04.02 | <a id="script-04-02"></a>[04_02_run_xcpd.py](../code/xcpd_integrated_qc/04_02_run_xcpd.py) | Check run eligibility, run XCP-D and validate its outputs. | Published pairs and profile | Validated runs and QC |
| 04.03 | <a id="script-04-03"></a>[04_03_container_entry.py](../code/xcpd_integrated_qc/04_03_container_entry.py) | Check the input query inside the container before starting XCP-D. | Filtered run and input contract | XCP-D execution or hold |
| 04.04 | <a id="script-04-04"></a>[04_04_slurm_task.py](../code/xcpd_integrated_qc/04_04_slurm_task.py) | Run one XCP-D task from a Slurm job array. | Array record and profile | One run attempt |
| 04.05 | <a id="script-04-05"></a>[04_05_qc_report.py](../code/xcpd_integrated_qc/04_05_qc_report.py) | Write HTML and JSON reports of each pair’s run-level QC. | Validated run metrics | Quality report |
| 04.06 | <a id="script-04-06"></a>[04_06_offload_completed.py](../code/xcpd_integrated_qc/04_06_offload_completed.py) | Move completed pairs to external storage after checksum verification. | Completed pair and destination | Verified archive |
| 04.07 | <a id="script-04-07"></a>[04_07_atlas_sources.py](../code/atlas_bold/04_07_atlas_sources.py) | Install pinned atlas sources and verify downloaded atlas files. | Atlas source pins | Installed atlas references |
| 04.08 | <a id="script-04-08"></a>[04_08_atlas_catalog.py](../code/atlas_bold/04_08_atlas_catalog.py) | Catalog installed atlases and their parcel labels. | Atlas source files | Atlas catalog |
| 04.09 | <a id="script-04-09"></a>[04_09_atlas_inputs.py](../code/atlas_bold/04_09_atlas_inputs.py) | Link raw BIDS runs to image IDs and map retained frames to acquisition times. | BIDS entities and frame masks | Run and frame mapping |
| 04.10 | <a id="script-04-10"></a>[04_10_atlas_contracts.py](../code/atlas_bold/04_10_atlas_contracts.py) | Read BIDS entities, compare image grids and validate repetition time. | Atlas and BOLD headers | Geometry and timing checks |
| 04.11 | <a id="script-04-11"></a>[04_11_extract_atlas_signals.py](../code/atlas_bold/04_11_extract_atlas_signals.py) | Extract mean BOLD time series and coverage for each atlas parcel. | Aligned BOLD and atlas | ROI time series and coverage |
| 04.12 | <a id="script-04-12"></a>[04_12_diagnose_coverage.py](../code/atlas_bold/04_12_diagnose_coverage.py) | Compare parcel coverage with EPI and anatomical tissue masks. | Masks, atlas and BOLD | Coverage diagnostics |
| 04.13 | <a id="script-04-13"></a>[04_13_test_threads.py](../code/reproducibility/04_13_test_threads.py) | Plan, run and assess trials across thread counts. | Frozen profiles and trial plan | Reproducibility report |
| 04.14 | <a id="script-04-14"></a>[04_14_priority.py](../code/reproducibility/04_14_priority.py) | Reserve worker capacity for a thread-count experiment. | Experiment and active jobs | Capacity decision |
| 04.15 | <a id="script-04-15"></a>[04_15_execute_thread_trials.py](../code/reproducibility/04_15_execute_thread_trials.py) | Execute isolated preprocessing and XCP-D trials at each thread setting. | Trial plan and source images | Isolated trial outputs |
| 04.16 | <a id="script-04-16"></a>[04_16_compare_thread_trials.py](../code/reproducibility/04_16_compare_thread_trials.py) | Compare trial outputs against reference geometry and numerical tolerances. | Reference and trial outputs | Numerical comparison |
<!-- /scripts -->

## 🟩 Code relationships

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project · Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

### 🟨 XCP-D

The stage command uses Docker. A separately launched Slurm task shares its backend. The backend uses 04_06 to verify pairs.

[![The postprocessing entry reaches the XCP-D backend through the imaging dispatcher and seeded runner. The backend checks pairs, launches the container and writes QC reports.](../../../.github/diagrams/04_00_code_xcpd.png)](../../../.github/diagrams/04_00_code_xcpd.png)

[Mermaid source](../../../.github/diagrams/04_00_code_xcpd.mmd) · [Dispatcher](../../04-preprocessing/code/sessionwise_preprocessing/03_01_imaging.py) · [Shared coordinator](../../support/start/support/imaging.py)

### 🟨 Optional atlas analysis

Atlas extraction uses a catalog, frame mappings and spatial checks. The coverage diagnostic reads the extraction results.

[![Atlas extraction uses the catalog, optional frame and run mappings, and shared spatial checks. The coverage diagnostic reads the extraction results.](../../../.github/diagrams/04_00_code_atlas.png)](../../../.github/diagrams/04_00_code_atlas.png)

[Mermaid source](../../../.github/diagrams/04_00_code_atlas.mmd) · [Atlas code](../code/atlas_bold/)

### 🟨 Optional thread trials

The trial runner compares thread settings. A priority wrapper can launch a frozen copy of the runner.

[![The trial runner executes and compares thread settings. A priority wrapper can launch a frozen copy of the runner.](../../../.github/diagrams/04_00_code_threads.png)](../../../.github/diagrams/04_00_code_threads.png)

[Mermaid source](../../../.github/diagrams/04_00_code_threads.mmd) · [Thread trial code](../code/reproducibility/)

[All stage guides](./)
