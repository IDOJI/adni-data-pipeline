# Build a BIDS dataset

[Run Step 3](../README.md#run) · [Scripts](../code/)

[![The converter organizes participant files into BIDS sessions and records the conversion evidence.](../../../.github/diagrams/02_00_code_conversion.png)](../../../.github/diagrams/02_00_code_conversion.png)

[Mermaid source](../../../.github/diagrams/02_00_code_conversion.mmd)

## Choose the input

The [Run command](../README.md#run) looks for participant folders directly under `$ADNI_WORK_DIR/`, under `$ADNI_WORK_DIR/nifti_from_dicom/` and in the output folder recorded by Step 2. If several locations contain participants, Step 3 stops before moving files. Append the chosen path as `NIFTI_DIR` to select one.

Step 3 needs no Step 1 files. If Step 2 recorded the chosen folder, its conversion record must still be present and unchanged.

## Pair scans by filename

The folder and filename must agree on participant and modality. Each `.nii.gz` needs a matching `.json`.

- With one T1w per participant, use it for each EPI. Additional sessions share the T1w NIfTI through hard links and use identical JSON sidecars backed by one original JSON.
- With multiple T1w images, pair by date first. Pair across dates only if exactly one EPI and one T1w remain.
- If the pairing is ambiguous, Step 3 stops before moving any files.

## BIDS metadata

Step 3 copies the dcm2niix fields and adds `ADNISubjectID`, `ImageID` and `StudyDate` from each Step 2 filename. For example, `999_S_0001_EPI_2020-01-01_I801` gives `999_S_0001`, `801` and `2020-01-01`. Only a resting BOLD sidecar receives `TaskName: rest`. A conflicting identity, date or task stops conversion before any files move.

## Restore names

Before moving files, Step 3 records each `original` and `bids` path in the `files` array of `metadata/bids_path_mapping.json`. Paths inside the study are relative to `$ADNI_WORK_DIR`. External paths are absolute.

JSON entries also record a `backup` path under `bids/sourcedata/conversion/original-json/`. The backup preserves the original JSON bytes. Recreate parent folders, then move each NIfTI from `bids` to `original` and each JSON from `backup` to `original`. Restore each shared T1w once. It has one JSON backup and additional NIfTI hard links.

## Session layout

The BIDS subject label is the ADNI participant ID (PTID) without underscores. For example, `123_S_4567` becomes `123S4567`, so the subject directory is `sub-123S4567/`.

The session label `ses-EPII801T1I902` uses the EPI and T1w Image IDs read from the filenames. The colored markers identify the three IDs in the example below. Omit the markers and their annotations when copying paths.

```text
bids/
├── dataset_description.json
├── participants.tsv
├── task-rest_bold.json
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

## Choose a revised BIDS destination

Use a new destination on the same filesystem. A second conversion requires a fresh set of input files because the first run moved them.

```sh
BIDS="$ADNI_WORK_DIR/02-bids/revised-rawdata"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" --bids "$BIDS"
```

Additional runs with a new destination preserve the first mapping and write `bids_path_mapping-2.json`, `bids_path_mapping-3.json` and so on.

## Source

The DICOM inventory includes code from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
