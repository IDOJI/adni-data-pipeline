# 🟥 RS-fMRI + T1w

Start at [Step 0](00-installation/README.md) once. Keep one private study folder (`ADNI_WORK_DIR`) and follow **Run** and **Verify** in each step. You can stop after Step 4 for preprocessed images.

<a id="steps-and-commands"></a>

## 🟩 Pipeline steps

| Step | What to check |
|---|---|
| [0 · Install the pipeline](00-installation/README.md) | Python environment, study folder and software for your steps |
| [1 · Select BOLD and T1w scans](01-selection/README.md) | Both Image IDs and acquisition dates in `metadata/bids_session_mapping.tsv` |
| [2 · Convert DICOM to NIfTI](02-dicom-to-nifti/README.md) | Matching NIfTI/JSON files in the participant’s `EPI/` and `T1/` folders |
| [3 · Build BIDS and verify pairs](03-bids/README.md) | The execution manifest and binding receipt in `02-bids/binding/` |
| [4 · Run MRIQC and fMRIPrep](04-preprocessing/README.md) | Session reports, confounds and `03-imaging/preprocessed-pairs.json` |
| [5 · Denoise and compute connectivity](05-postprocessing/README.md) | Successful XCP-D runs and any QC skips |
| [6 · Export tables and matrices](06-export/README.md) | Each run’s `scans.tsv` entry and labelled `fc.tsv` |
| [7 · Review imaging and clinical eligibility](07-quality-control/README.md) | Preview, resolve reviews, then compare final imaging decisions with `inclusion_audit.tsv` |
| [8 · Harmonize connectivity with ComBat](08-harmonization/README.md) | Scanner audit, cohort design and original versus adjusted edges |

Step 6 is an optional export. Step 7 requires human review. Step 8 applies to eligible cross-sectional cohorts.

<a id="archive-commands"></a>

## 🟩 Working with a study

- [Try three synthetic scans](support/reproducibility/00_07_run_examples.md#offline-image-id-pairing-example) or [process public images](support/reproducibility/00_07_run_examples.md#real-public-image-example).
- [Find your files](support/docs/00_18_study_folder_by_stage.md) or [review a hold or error](support/docs/00_18_study_folder_by_stage.md#error-workbook).
- [Pack, verify and merge participant archives](support/docs/00_20_archive.md) after processing a batch.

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
