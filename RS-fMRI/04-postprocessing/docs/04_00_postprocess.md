# 04.00 · XCP-D postprocessing scripts

[Run postprocessing and find the results](../README.md#run).

<a id="input"></a><a id="input-paths"></a>

## 🟩 Input paths

The BIDS path identifies the study. The runner verifies the stage 03 handoff and mounts each pair’s complete `fmriprep/` directory read-only at `/input`. The session name comes from `execution_session_label` in `pair_metadata.json`. Here `*` stands for the BIDS filename prefix.

```text
study/03-imaging/results/999_S_9999/EPI_20200101_MT1_20200101/
├── pair_metadata.json
├── mriqc/                                         # source quality measures
└── fmriprep/                                      ← XCP-D /input
    ├── dataset_description.json
    ├── sourcedata/freesurfer/sub-ADNI999S9999_ses-EPI20200101T1W20200101/scripts/recon-all.log
    └── sub-ADNI999S9999/ses-EPI20200101T1W20200101/
        ├── anat/
        │   ├── *_desc-preproc_T1w.nii.gz
        │   ├── *_desc-brain_mask.nii.gz
        │   ├── *_dseg.nii.gz
        │   ├── *_space-MNI152NLin6Asym*_desc-brain_mask.nii.gz
        │   ├── *_from-T1w_to-MNI152NLin6Asym_mode-image_xfm.h5
        │   └── *_from-MNI152NLin6Asym_to-T1w_mode-image_xfm.h5
        └── func/
            ├── *_space-MNI152NLin6Asym_res-2_desc-preproc_bold.nii.gz
            ├── *_space-MNI152NLin6Asym_res-2_desc-preproc_bold.json
            ├── *_space-MNI152NLin6Asym_res-2_boldref.nii.gz
            ├── *_space-MNI152NLin6Asym_res-2_desc-brain_mask.nii.gz
            ├── *_desc-confounds_timeseries.tsv
            └── *_desc-confounds_timeseries.json
```

<a id="processing-order"></a>

## 🟩 Processing order

[![Runs that pass motion and duration checks proceed to denoising, censoring, regional measures and connectivity.](../../../.github/diagrams/04_00_postprocessing.png)](../../../.github/diagrams/04_00_postprocessing.png)

[Mermaid source](../../../.github/diagrams/04_00_postprocessing.mmd)

The study profile uses an FD threshold of 0.3 mm and requires 240 seconds of retained data. Stage 06 records final cohort inclusion. [XCP-D 26.2.0 methods](https://xcp-d.readthedocs.io/en/26.2.0/workflows.html)

Add `--dry-run` to preview available slots and the limiting resource. Cap this run with `--max-cpus`, `--max-memory-gib` or `--max-jobs`. The scheduler measures the first eligible acquisition and rechecks CPU, memory and free space before starting another.

<a id="scripts"></a>

## 🟩 Scripts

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
