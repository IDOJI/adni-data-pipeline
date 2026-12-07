# 🟥 🧭 Find a processing stage

For the copy-and-paste commands, start with the [seven-stage study guide](../../README.md). Implementation files live in the numbered study-stage directories. The historical paths here keep earlier commands and run records usable.

## 🟩 Processing stages

| Study stage | Processing folders |
|---|---|
| 🔎 [1 · Select scans](../../01-selection/docs/01_00_select_scans.md) | [Source quality records](../../01-selection/docs/01_02_check_source_quality.md) → [collection audit and date-based pairing](../../01-selection/docs/01_03_pair_epi_t1w.md) |
| 📦 [2 · Download and convert](../../03-bids/docs/02_00_prepare_bids.md) | [IDA download](../../03-bids/docs/02_02_download_images.md) → [dcm2niix by Image ID](../../03-bids/docs/02_04_convert_dicom.md) → [Philips slice timing when needed](../../03-bids/docs/02_05_restore_philips_slice_timing.md) → [verify the converted image pairs](../../03-bids/docs/02_08_verify_image_pairs.md) |
| 🧠 [3 · Process and review](../../04-preprocessing/README.md) | [Check acquisition settings](../../03-bids/docs/02_06_review_clinica_conversion.md) → [MRIQC](../../04-preprocessing/docs/03_02_measure_image_quality.md) → [fMRIPrep](../../04-preprocessing/docs/03_04_process_sessionwise.md) → [motion and surface QC](../../07-quality-control/docs/06_02_review_imaging_quality.md) → [XCP-D and final imaging QC](../../05-postprocessing/docs/04_01_denoise_and_check_results.md) → [clinical checks](../../07-quality-control/docs/06_04_validate_clinical_matches.md) → [eligibility](../../07-quality-control/docs/06_05_audit_eligibility.md) |
| 📊 [4 · Harmonize connectivity](../../08-harmonization/docs/07_00_harmonize.md) | [Fit cross-sectional ComBat on XCP-D connectivity](../../08-harmonization/docs/07_01_fit_fc_harmonization.md) |

The [full index](../docs/00_01_protocol_index.md#steps-and-commands) also covers the volume-only profile, atlas extraction, scalar export and reproducibility experiments. For sources and assumptions, see the [stage evidence register](../docs/00_09_stage_evidence.md).

Adapted and modified from [statMINDlab/ADNI_fMRI_protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3). The original [GPL license](LICENSE) and [citation](CITATION.cff) are retained.
