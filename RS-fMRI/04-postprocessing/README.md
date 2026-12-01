# 04 · Postprocess with XCP-D

## Overview

XCP-D denoises the eligible runs published by stage 03 and writes regional time series, Pearson connectivity matrices, ALFF, ReHo and QC reports.

## Run postprocessing

From `RS-fMRI/` after [setup](../support/docs/00_04_setup.md), replace the quoted path with the same study’s `02-bids/rawdata` folder. Keep its stage 03 records and complete fMRIPrep derivatives in place.

```sh
.venv/bin/python 04-postprocessing/code/04_00_postprocess.py "/absolute/path/to/my ADNI study/02-bids/rawdata"
```

The runner records completion in `03-imaging/processed-pairs.json` within your study. [Find each run’s derivatives and QC report](docs/04_01_denoise_and_check_results.md)

<a id="input"></a>

## Input paths

The BIDS path identifies the study. The runner verifies the stage 03 handoff and mounts each pair’s complete `fmriprep/` directory read-only at `/input`. The session name comes from `execution_session_label` in `pair_metadata.json`. Here `*` stands for the BIDS filename prefix.

```text
study/03-imaging/results/999_S_9999/EPI_20200101_MT1_20200101/
├── pair_metadata.json
├── mriqc/                                         # source quality measures
└── fmriprep/                                      ← XCP-D /input
    ├── dataset_description.json
    ├── sourcedata/freesurfer/sub-ADNI999S9999_ses-EPI20200101T1w20200101/scripts/recon-all.log
    └── sub-ADNI999S9999/ses-EPI20200101T1w20200101/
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

## Processing order

```mermaid
flowchart TD
    A["Check resources and verify the preprocessing handoff"] --> B["Match BOLD, confounds, masks, anatomy and QC to the run"]
    B --> C{"Pass run-level input and motion checks?"}
    C -->|No| H["Record the reason"]
    C -->|Yes| D["Identify initial nonsteady volumes and flag FD above 0.3 mm"]
    D --> E{"At least 240 seconds retained?"}
    E -->|No| H
    E -->|Yes| F["Remove initial nonsteady volumes and despike BOLD"]
    F --> G["Interpolate flagged samples, detrend and filter at 0.01–0.08 Hz"]
    G --> I["Fit 36 nuisance terms on retained samples and remove their contribution"]
    I --> J["Censor flagged samples and extract unsmoothed 256-region time series"]
    J --> K["Calculate a labelled Pearson FC matrix"]
    I --> L["Generate ALFF, ReHo, 6 mm smoothed images and QC reports"]
    K --> M["Validate derivatives and record completion"]
    L --> M

    classDef input fill:#C9E5FF,stroke:#356B9A,color:#15334D,stroke-width:2px
    classDef process fill:#E6D8FA,stroke:#76549B,color:#39234D,stroke-width:2px
    classDef review fill:#FFE1A3,stroke:#8A6019,color:#472F08,stroke-width:2px
    classDef output fill:#ABE5CF,stroke:#2A745E,color:#123E32,stroke-width:2px
    classDef hold fill:#FFCDC4,stroke:#A24842,color:#542922,stroke-width:2px,stroke-dasharray:5 3
    class A,B input
    class D,F,G,I,J process
    class C,E review
    class K,L,M output
    class H hold
```

The study profile uses an FD threshold of 0.3 mm and requires 240 seconds of retained data. Stage 06 records final cohort inclusion. [XCP-D 26.2.0 methods](https://xcp-d.readthedocs.io/en/26.2.0/workflows.html)

## Scripts and export

[Code](code/) · [Script table](docs/04_00_postprocess.md#scripts) · [Stage guides](docs/) · [05 · Export](../05-export/README.md)
