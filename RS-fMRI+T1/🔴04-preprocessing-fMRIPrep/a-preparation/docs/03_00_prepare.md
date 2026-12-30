# Prepare inputs for MRIQC and fMRIPrep

[Run Step 4A](../README.md#run) · [Scripts](../code/)

[![Step 4A checks the source records, recovers missing metadata and verifies each pair before Step 4B.](../../../../.github/diagrams/04a_code_preparation.png)](../../../../.github/diagrams/04a_code_preparation.png)

[Mermaid source](../../../../.github/diagrams/04a_code_preparation.mmd)

## Prepare the study

Step 4A reads the last successful [BIDS conversion](../../../🔴03-bids/README.md) and the [Step 1 QC records](../../../🔴01-selection/docs/01_02_check_source_quality.md). For an [existing dataset](02_08_verify_image_pairs.md#bind-an-existing-dataset), supply the BIDS path and conversion evidence.

1. Check the selected images against the conversion records. Step 4A reads the original JSON files from the input folder recorded in the Step 3 `conversion.json`, checks their hashes and reproduces the added fields. Restore a missing series UID in a working copy only when Step 1 and the Step 2 DICOM evidence agree.
2. Verify each BOLD–T1w pair against the selected Image IDs, acquisition dates, series UIDs and file hashes. Record the verified inputs in a binding receipt.
3. [Read the decision](02_08_verify_image_pairs.md#read-the-decision) for each pair. Step 4B uses only pairs marked `PREPROCESSING_READY`.

## Review the metadata

Step 4A recovers a missing BOLD phase-encoding direction or [Philips slice timing](02_05_restore_philips_slice_timing.md) only when the evidence supports a unique result. Check `metadata/preparation.json` in the binding folder. Step 4B uses the prepared BOLD or T1w sidecar copies from `metadata/` when available. The BIDS files stay intact.

Step 4A finds the source tables automatically. To check specific source paths, append `--mayo-qc PATH` or `--philips-nfq PATH` to the [Step 4A command](../README.md#run). Each file must match the Step 1 record. All recorded NFQ exports are checked for conflicting matches. Use a fresh `--binding-dir` when changing the settings of an existing preparation.

## Restore a missing phase-encoding direction

Step 4A checks the recorded Mayo GO/2 and MRIQC rows against the Image ID, participant, acquisition date, LONI series and DICOM series UID. It maps a unique AP or PA direction to the NIfTI voxel axis. An invalid existing value or conflicting evidence leaves the pair on hold.

[Mayo QC specification](https://adni.bitbucket.io/reference/docs/MAYOADIRL_MRI_IMAGEQC/ADNI_data_file_specifications_quality.pdf#page=3) · [BIDS direction convention](https://bids-specification.readthedocs.io/en/stable/modality-specific-files/magnetic-resonance-imaging-data.html#in-plane-spatial-encoding)

## Source

The Philips timing parser includes code from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3). See the [project adaptations](../../../support/NOTICE.md).
