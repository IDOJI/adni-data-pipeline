# Build a BIDS dataset

[Run Step 3](../README.md#run) · [Scripts](../code/)

[![The converter organizes participant files into BIDS sessions and records the conversion evidence.](../../../.github/diagrams/02_00_code_conversion.png)](../../../.github/diagrams/02_00_code_conversion.png)

[Mermaid source](../../../.github/diagrams/02_00_code_conversion.mmd)

## Choose the input

The [Run command](../README.md#run) passes the study folder first. Step 3 uses the verified Step 2 path in `metadata/nifti.json`. For standalone inputs it looks for `Step02/` and earlier layouts. If several locations contain participants and there is no active Step 2 record, pass the chosen `NIFTI_DIR` after the study path and before `--bids`.

The Python command also accepts `Step02/` itself as the first argument. Earlier studies can use `Step2_dcm to nifti/`, `nifti_from_dicom/` or participant folders directly under the study root. For the latter two layouts the command defaults to `bids/` when you omit `--bids`.

Step 3 needs no Step 1 files. If Step 2 recorded the chosen folder, its conversion record must still be present and unchanged.

## Pair scans by filename

The folder and filename must agree on participant and modality. Each `.nii.gz` needs a matching `.json`.

- With one T1w per participant, use it for each EPI. Each session receives an independent T1w copy and a JSON sidecar. One original JSON copy is preserved per image.
- With multiple T1w images, pair by date first. Pair across dates only if exactly one EPI and one T1w remain.
- If the pairing is ambiguous, Step 3 stops before publishing any files.

## BIDS metadata

Step 3 copies the dcm2niix fields and adds `ADNISubjectID`, `ImageID` and `StudyDate` from each Step 2 filename. For example, `999_S_0001_EPI_2020-01-01_I801449` gives `999_S_0001`, `801449` and `2020-01-01`. Only a resting BOLD sidecar receives `TaskName: rest`. A conflicting identity, date or task stops conversion before publication.

Step 3 checks each copy before publishing the complete `Step03/` directory. The `--bids` path selects a different destination. Step 3 records the actual dataset path, conversion record and its hash in `metadata/current.json`. Step 4A updates that file when preparation succeeds.

Keep the [conversion records and original JSON backups](../../support/docs/00_20_archive.md#batch-records) with each batch.

## Restore names

Step 3 records each `original` and `bids` path in the `files` array of `metadata/bids_path_mapping.json`. Resolve relative paths from the study folder that contains both step folders. External paths are absolute. A new conversion to another folder keeps the prior mapping and writes `bids_path_mapping-2.json` or the next available number.

JSON entries also record a `backup` path under `Step03/sourcedata/conversion/original-json/`. The backup preserves the original JSON bytes. The Step 2 originals remain in place. If restoration is needed, recreate parent folders and copy a NIfTI from a BIDS session and its original JSON from `backup` to the original paths. Each image has one JSON backup.

## Session layout

The BIDS subject label is the ADNI participant ID (PTID) without underscores. For example, `123_S_4567` becomes `123S4567`, so the subject directory is `sub-123S4567/`.

The session label `ses-EPII801T1I902` uses the EPI and T1w Image IDs read from the filenames. The colored markers identify the three IDs in the example below. Omit the markers and their annotations when copying paths.

```text
Step03/
├── dataset_description.json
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

Use a new destination. Set `ADNI_WORK_DIR` to the study folder for this example. A second conversion can reuse the unchanged Step 2 inputs.

```sh
STEP_NAME="revised-rawdata"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴03-bids/code/02_00_prepare_bids.py" \
  "$ADNI_WORK_DIR" --bids "$ADNI_WORK_DIR/$STEP_NAME"
```

Additional runs with a new destination preserve the first mapping and write `bids_path_mapping-2.json`, `bids_path_mapping-3.json` and so on.

## Source

The DICOM inventory includes code from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
