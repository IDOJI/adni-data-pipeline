# Build a BIDS dataset

[Run Step 3](../README.md#run) · [Scripts](../code/)

[![The converter organizes participant files into BIDS sessions and records the conversion evidence.](../../../.github/diagrams/02_00_code_conversion.png)](../../../.github/diagrams/02_00_code_conversion.png)

[Mermaid source](../../../.github/diagrams/02_00_code_conversion.mmd)

## Choose the input

The default command reads the last successful Step 2 output or `nifti_from_dicom/` in the study folder. For another source, append one of these options to the [Step 3 command](../README.md#run).

- `"/path/to/participants"` selects a root of participant NIfTI and JSON folders.
- `--dicom "/path/to/downloads"` converts extracted DICOMs directly to BIDS. Use [Step 2](../../🔴02-dicom-to-nifti/README.md) to retain separate participant NIfTI folders.

Use `--selection PATH` for a Step 1 receipt stored elsewhere. Check the recorded paths and hashes if an input moved or changed.

## Session layout

The BIDS subject label is the ADNI participant ID (PTID) without underscores. For example, `123_S_4567` becomes `123S4567`, so the subject directory is `sub-123S4567/`.

The session label `ses-EPII801T1I902` pairs EPI I801 with T1w I902. The colored markers identify the three IDs in the example below. Omit the markers and their annotations when copying paths.

```text
bids/
├── dataset_description.json
├── participants.tsv
└── sub-123S4567/                     🔵 Subject ID: 123S4567
    └── ses-EPII801T1I902/            🟠 EPI ID: 801 · 🟣 T1w ID: 902
        ├── func/
        │   ├── sub-123S4567_ses-EPII801T1I902_task-rest_bold.nii.gz
        │   └── sub-123S4567_ses-EPII801T1I902_task-rest_bold.json
        ├── anat/
        │   ├── sub-123S4567_ses-EPII801T1I902_T1w.nii.gz
        │   └── sub-123S4567_ses-EPII801T1I902_T1w.json
        └── sub-123S4567_ses-EPII801T1I902_scans.tsv
```

The converter records each Image ID and its output in `sourcedata/conversion/`. Keep these records with the dataset. [Step 4A](../../🔴04-preprocessing-fMRIPrep/a-preparation/README.md) handles metadata recovery and pair verification.

## Choose a revised BIDS destination

Use a fresh folder for a new conversion.

```sh
BIDS="$ADNI_WORK_DIR/02-bids/revised-rawdata"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" --bids "$BIDS"
```

Review `$BIDS/sourcedata/conversion/conversion-audit.tsv`. Step 4A reads the last successful conversion automatically.

## Source

The DICOM inventory includes code from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
