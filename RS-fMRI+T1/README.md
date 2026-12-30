# 🟥 RS-fMRI + T1w

Each step writes to `$ADNI_WORK_DIR/$STEP_NAME` and reads the recorded inputs. In Step 3, set `REPO` and `ADNI_WORK_DIR` directly. For multiple batches, use a separate study per batch through Step 5, then their common parent for Steps 6–9. [See the folder layout](support/docs/00_18_study_folder_by_stage.md).

<a id="steps-and-commands"></a>

## 🟩 Pipeline steps

- [0 · Set up the environment](🔴00-installation/README.md)
- [1 · Select BOLD and T1w scans](🔴01-selection/README.md)
- [2 · Convert DICOM to NIfTI](🔴02-dicom-to-nifti/README.md)
- [3 · Build BIDS](🔴03-bids/README.md)
- [4 · Preprocess fMRI with fMRIPrep](🔴04-preprocessing-fMRIPrep/README.md)
  - [4A · Prepare inputs and check pair readiness](🔴04-preprocessing-fMRIPrep/a-preparation/README.md)
  - [4B · Run MRIQC and fMRIPrep](🔴04-preprocessing-fMRIPrep/b-preprocessing/README.md)
- [5 · Denoise and compute connectivity with XCP-D](🔴05-postprocessing-XCP-D/README.md)
- [6 · Archive and merge batches](🔴06-archive-merge/README.md)
- [7 · Review imaging and clinical eligibility](🔴07-quality-control/README.md)
- [8 · Export eligible scans and results](🔴08-export/README.md)
- [9 · Harmonize connectivity with ComBat](🔴09-harmonization/README.md)

For preprocessed images and confounds, stop after Step 4B. Step 6 can be skipped for a single study. Step 7 requires human review. Step 8 exports eligible runs. Step 9 applies to eligible cross-sectional cohorts.

<a id="archive-commands"></a>

## 🟩 Working with a study

- [Try three synthetic scans](support/reproducibility/00_07_run_examples.md#offline-image-id-pairing-example) or [process public images](support/reproducibility/00_07_run_examples.md#real-public-image-example).
- [Find your files](support/docs/00_18_study_folder_by_stage.md) or [review a hold or error](support/docs/00_18_study_folder_by_stage.md#error-workbook).
- [Pack, verify and merge participant archives](🔴06-archive-merge/docs/06_00_archive.md) after processing a batch.

[Methods and validation](support/docs/) · [Shared tools](support/) · [All workflows](../README.md)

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
