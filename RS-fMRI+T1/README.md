# 🟥 RS-fMRI + T1w

This pipeline pairs resting-state functional MRI (rs-fMRI) with T1-weighted structural MRI (T1w). The functional scans use blood oxygenation level–dependent (BOLD) contrast and an echo-planar imaging (EPI) readout. Steps 1 and 2 label these scans `EPI`. Step 3 stores them as `*_bold.nii.gz` in each BIDS session’s `func/` folder.

## 🟩 Study folders and paths

Set `REPO` to the repository path. Keep study data outside the repository. This example uses two private folders, `processing/` for Steps 0–5 and `analysis/` for pooled review and export. Each Run block sets `STEP_NAME` for its output folder.

```text
adni-work/
├── processing/                            # ADNI_WORK_DIR for Steps 0–5
│   ├── 01-collections/
│   ├── 02-sourcedata/
│   ├── shared-clindata/
│   ├── shared-review/
│   ├── shared-metadata/
│   ├── work/
│   ├── Step00_installation/
│   ├── Step01_selection/
│   ├── Step02_dicom-to-nifti/
│   ├── Step03_BIDS/
│   ├── Step04A_preparation/               # Optional
│   ├── Step04B_preprocessing-fMRIPrep/
│   │   └── <PTID>/
│   └── Step05_postprocessing-XCP-D/
│       └── <PTID>/
└── analysis/                              # ADNI_WORK_DIR for Steps 6–9
    ├── shared-clindata/                   # If clinical tables are needed
    ├── shared-review/
    ├── shared-metadata/
    ├── Step06_archive-merge/
    │   ├── archives/
    │   │   └── <PTID>.zip
    │   └── cohort/
    ├── Step07_quality-control/
    ├── Step08_export/
    └── Step09_harmonization/              # Optional
```

At [Step 6](🔴06-archive-merge/README.md#run), set `SOURCE_STUDY` to the completed processing folder and switch `ADNI_WORK_DIR` to the analysis folder. Collect one ZIP per participant from any processing study in `archives/`. Verify the selected ZIPs and merge them into `cohort/` before Step 7.

[Resume an existing study](🔴00-installation/docs/00_01_environment.md#existing-study) · [Detailed folder trees by step](support/docs/00_18_study_folder_by_stage.md)

<a id="archive-commands"></a>
<a id="steps-and-commands"></a>

## 🟩 Pipeline steps

- [0 · Install the pipeline](🔴00-installation/README.md)
- [1 · Select BOLD and T1w scans](🔴01-selection/README.md)
- [2 · Convert DICOM to NIfTI](🔴02-dicom-to-nifti/README.md)
- [3 · Build BIDS](🔴03-bids/README.md)
- [4 · Preprocess fMRI with fMRIPrep](🔴04-preprocessing-fMRIPrep/README.md)
  - [4A · Optionally prepare inputs and check pair readiness](🔴04-preprocessing-fMRIPrep/a-preparation/README.md)
  - [4B · Run MRIQC and fMRIPrep directly from Step 3](🔴04-preprocessing-fMRIPrep/b-preprocessing/README.md)
- [5 · Denoise and compute connectivity with XCP-D](🔴05-postprocessing-XCP-D/README.md)
- [6 · Pack and merge participant ZIPs](🔴06-archive-merge/README.md)
- [7 · Review imaging and clinical eligibility](🔴07-quality-control/README.md)
- [8 · Export eligible scans and results](🔴08-export/README.md)
- [9 · Harmonize connectivity with ComBat](🔴09-harmonization/README.md)


<a id="references"></a>

# 🟥 References

**Papers**

- Arani et al. (2024). [Design and validation of the ADNI MR protocol](https://doi.org/10.1002/alz.14162).
- Rutherford et al. (2026, Research Square preprint). [A Pipeline for ADNI Resting-State Functional MRI Processing and Quality Control](https://doi.org/10.21203/rs.3.rs-11132707/v1).
- Gorgolewski et al. (2016). [The brain imaging data structure, a format for organizing and describing outputs of neuroimaging experiments](https://doi.org/10.1038/sdata.2016.44).
- Esteban et al. (2017). [MRIQC: Advancing the automatic prediction of image quality in MRI from unseen sites](https://doi.org/10.1371/journal.pone.0184661).
- Esteban et al. (2019). [fMRIPrep: a robust preprocessing pipeline for functional MRI](https://doi.org/10.1038/s41592-018-0235-4).
- Mehta et al. (2024). [XCP-D: A robust pipeline for the post-processing of fMRI data](https://doi.org/10.1162/imag_a_00257).
- Yu et al. (2018). [Statistical harmonization corrects site effects in functional connectivity measurements from multi-site fMRI data](https://doi.org/10.1002/hbm.24241).

**GitHub repositories**

- statMINDlab/ADNI_fMRI_protocol. [Public copy of the original protocol at the cited revision](https://github.com/PRAGYA-1998/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3)
- DICOM-to-NIfTI conversion. [rordenlab/dcm2niix](https://github.com/rordenlab/dcm2niix)
- MRI quality assessment. [nipreps/mriqc](https://github.com/nipreps/mriqc)
- fMRI preprocessing. [nipreps/fmriprep](https://github.com/nipreps/fmriprep)
- fMRI denoising and connectivity. [PennLINC/xcp_d](https://github.com/PennLINC/xcp_d)
- ComBat harmonization. [Jfortin1/neuroCombat](https://github.com/Jfortin1/neuroCombat)
