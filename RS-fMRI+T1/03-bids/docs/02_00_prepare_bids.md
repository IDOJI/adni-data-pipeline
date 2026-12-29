# Build and repair a BIDS dataset

[Run Step 3](../README.md#run) · [Scripts](../code/)

## Conversion and binding

[![Participant files pass through convert and bind to produce the verified pair records.](../../../.github/diagrams/02_00_code_conversion.png)](../../../.github/diagrams/02_00_code_conversion.png)

[Mermaid source](../../../.github/diagrams/02_00_code_conversion.mmd)

## Choose the input

- `convert` reads the last successful Step 2 output or defaults to `nifti_from_dicom/` in the study folder. To override this path, append the participant folder root after `convert`.
- `convert --dicom "/path/to/downloads"` builds BIDS directly from extracted DICOMs. Use [Step 2](../../02-dicom-to-nifti/README.md) to keep participant NIfTI folders.
- `bind` uses the last successful BIDS conversion or binding. For [existing BIDS](02_08_verify_image_pairs.md), supply the dataset and independent conversion evidence.

If a recorded output has changed or moved, check the original paths before retrying. The command stops when it cannot verify the recorded output.

## Session layout

A session label records the EPI and T1w Image IDs. For example, `ses-EPII801T1I902` pairs EPI I801 with T1w I902.

```text
bids/
├── dataset_description.json
├── participants.tsv
└── sub-123S4567/
    └── ses-EPII801T1I902/
        ├── func/
        │   ├── sub-123S4567_ses-EPII801T1I902_task-rest_bold.nii.gz
        │   └── sub-123S4567_ses-EPII801T1I902_task-rest_bold.json
        └── anat/
            ├── sub-123S4567_ses-EPII801T1I902_T1w.nii.gz
            └── sub-123S4567_ses-EPII801T1I902_T1w.json
```

The first `bind` writes `02-bids/binding/07.binding-receipt.json`. [Review the manifest](02_08_verify_image_pairs.md#read-the-decision) in the same folder.

## Restore a missing phase-encoding direction

A missing or invalid BOLD `PhaseEncodingDirection` skips the pair. Check `metadata/pipeline_errors.xlsx`. Only a missing value can be recovered.

For a fresh conversion, append `--mayo-qc "$ADNI_WORK_DIR/LONI_download/clindata/MAYO_GO2.csv"` using the exact table from Step 1. For [missing Philips slice timing](02_05_restore_philips_slice_timing.md), use `--philips-nfq`.

Mayo recovery requires agreement on the Image ID, participant, acquisition date, LONI series and DICOM series UID. The converter maps a unique AP or PA value to the NIfTI voxel axis. Existing directions stay intact. Blank, indeterminate or conflicting evidence leaves the direction unresolved.

Binding checks the source tables and replays the repair against the sidecar hashes in `sourcedata/conversion/conversion.json`. [Mayo QC specification](https://adni.bitbucket.io/reference/docs/MAYOADIRL_MRI_IMAGEQC/ADNI_data_file_specifications_quality.pdf#page=3) · [BIDS direction convention](https://bids-specification.readthedocs.io/en/stable/modality-specific-files/magnetic-resonance-imaging-data.html#in-plane-spatial-encoding)

## Choose a revised BIDS destination

Set the new BIDS path once. Run both commands in the same terminal as [Step 3](../README.md#run).

```sh
BIDS="$ADNI_WORK_DIR/02-bids/revised-rawdata"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" convert --bids "$BIDS"
```

Review `$BIDS/sourcedata/conversion/conversion-audit.tsv`. The next command reads the new dataset automatically.

```sh
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" bind
```

Each new destination gets `binding-2/`, `binding-3/` and so on. Repeating `bind` rechecks the same folder. Earlier results stay intact.

## Source

The DICOM inventory, Philips timing and session QC tools include code from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
