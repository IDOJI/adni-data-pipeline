# 🟥 04 · Denoise fMRI and compute connectivity with XCP-D

## 🟩 Overview

XCP-D denoises the eligible runs published by stage 03 and writes regional time series, Pearson connectivity matrices, ALFF, ReHo and QC reports.

## 🟩 Set local paths

Set `REPO` to your code checkout. Set `ADNI_WORK_DIR` to the same private work folder used in stage 01 (the folder containing `01-selection/`). Run the blocks in the same terminal.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
BIDS="$ADNI_WORK_DIR/02-bids/rawdata"
RSFMRI="$REPO/RS-fMRI"
[ -e "$REPO/.git" ] || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
```

On first use, [install the Python environment](../support/docs/00_03_installation.md#install-the-python-environment) and [set up the study folder](../support/docs/00_04_setup.md#choose-a-home-for-your-data).

## 🟩 Run postprocessing

Load the [XCP-D image](../support/docs/00_03_installation.md#load-xcp-d-when-starting-stage-04) and keep the stage 03 records and fMRIPrep derivatives in the same study.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/04-postprocessing/code/04_00_postprocess.py" "$BIDS"
```

The command runs XCP-D on eligible pending runs and records completion in `03-imaging/processed-pairs.json`. Add `--dry-run` for a resource preview. [Derivatives and QC reports](docs/04_01_denoise_and_check_results.md)

<a id="input"></a>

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

## 🟩 Processing order

[![Runs that pass motion and duration checks proceed to denoising, censoring, regional measures and connectivity.](../../.github/diagrams/04_00_postprocessing.png)](../../.github/diagrams/04_00_postprocessing.png)

[Mermaid source](../../.github/diagrams/04_00_postprocessing.mmd)

The study profile uses an FD threshold of 0.3 mm and requires 240 seconds of retained data. Stage 06 records final cohort inclusion. [XCP-D 26.2.0 methods](https://xcp-d.readthedocs.io/en/26.2.0/workflows.html)

## 🟩 Scripts and export

[Code](code/) · [Script table](docs/04_00_postprocess.md#scripts) · [Stage guides](docs/) · [05 · Export analysis tables and connectivity matrices](../05-export/README.md)
