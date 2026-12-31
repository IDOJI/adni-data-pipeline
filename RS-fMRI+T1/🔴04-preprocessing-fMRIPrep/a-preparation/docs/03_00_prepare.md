# Prepare inputs for MRIQC and fMRIPrep

[Run Step 4A](../README.md#run) · [Scripts](../code/)

[![Step 4A checks the source records, recovers missing metadata and verifies each pair before Step 4B.](../../../../.github/diagrams/04a_code_preparation.png)](../../../../.github/diagrams/04a_code_preparation.png)

[Mermaid source](../../../../.github/diagrams/04a_code_preparation.mmd)

## Prepare the study

Use the complete [Step 3 dataset](../../../🔴03-bids/README.md#output) or a [Step 6 reprocessing study](../../../🔴06-archive-merge/docs/06_00_archive.md#reprocess-from-participant-zips). For [external BIDS imports](02_08_verify_image_pairs.md#bind-an-existing-dataset), follow the separate evidence requirements.

1. Verify the selected pairs and conversion evidence in `sub-*_mapping.json`. Older inputs keep their evidence in the adjacent `subject.json`. Step 4A restores a missing series UID only when the selected scan and the recorded DICOM series evidence agree.
2. Verify each BOLD–T1w pair against the selected Image IDs, acquisition dates, series UIDs and file hashes. Record the verified inputs in a binding receipt.
3. [Read the decision](02_08_verify_image_pairs.md#read-the-decision) for each pair. Step 4B uses only pairs marked `PREPROCESSING_READY`.

## Review the metadata

Step 4A recovers a missing BOLD phase-encoding direction or [Philips slice timing](02_05_restore_philips_slice_timing.md) only when the evidence supports a unique result. Step 4A copies each repaired JSON into `metadata/` in the binding folder, preserving its path relative to the BIDS dataset. It records both hashes in `metadata/preparation.json`. The execution plan points to the repaired copy when present and to the original Step 3 JSON otherwise.

Step 4A uses the Mayo and Philips rows retained in Step 3. Missing or ambiguous evidence cannot authorize a repair. The optional `--mayo-qc PATH` and `--philips-nfq PATH` flags compare a supplied file with its saved digest. For revised settings, use `--binding-dir "$ADNI_WORK_DIR/revised-binding"` with an unused folder in place of `--step-dir`.

## Restore a missing phase-encoding direction

Step 4A checks the recorded Mayo GO/2 and MRIQC rows against the Image ID, participant, acquisition date, LONI series and DICOM series UID. It maps a unique AP or PA direction to the NIfTI voxel axis. An invalid existing value or conflicting evidence leaves the pair on hold.

[Mayo QC specification](https://adni.bitbucket.io/reference/docs/MAYOADIRL_MRI_IMAGEQC/ADNI_data_file_specifications_quality.pdf#page=3) · [BIDS direction convention](https://bids-specification.readthedocs.io/en/stable/modality-specific-files/magnetic-resonance-imaging-data.html#in-plane-spatial-encoding)

## Participant record

Check `<PTID>/<PTID>_preparation.json` for decisions and repair hashes. Keep an existing `subject.json` in place when resuming an older run.

## Source

The Philips timing parser includes code from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3). See the [project adaptations](../../../support/NOTICE.md).
