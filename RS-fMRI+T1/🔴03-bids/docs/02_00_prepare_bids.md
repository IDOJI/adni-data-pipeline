# Build a BIDS dataset

[Run Step 3](../README.md#run) · [Scripts](../code/)

[![The converter organizes participant files into BIDS sessions and records the conversion evidence.](../../../.github/diagrams/02_00_code_conversion.png)](../../../.github/diagrams/02_00_code_conversion.png)

[Mermaid source](../../../.github/diagrams/02_00_code_conversion.mmd)

## Choose the input

The [Run command](../README.md#run) passes the study folder first and the Step 2 results folder second. Set `PREVIOUS_STEP` to the folder name under `ADNI_WORK_DIR`. For `/path/to/adni-work/Step2/`, use `PREVIOUS_STEP="Step2"`. The second path (`NIFTI_DIR`) takes precedence over automatic selection. The `--bids` option sets the output path.

For a Step 2 conversion, keep `sourcedata/conversion/` inside the input folder. Step 3 checks the audit, image and sidecar hashes, and DICOM series records there. It stops if an image is held or missing. For standalone NIfTI and JSON pairs, Step 3 uses the participant folders and filenames to check the pairs.

If you omit `NIFTI_DIR`, Step 3 looks for participant folders in `Step02/`, `Step2_dcm to nifti/`, `nifti_from_dicom/` or the study root. If several locations match, specify the input path. The Python command also accepts `Step02/` itself as the first argument. With participants in `nifti_from_dicom/` or the study root, the output defaults to `bids/` when you omit `--bids`.

## Pair scans by filename

The folder and filename must agree on participant and modality. Each `.nii.gz` needs a matching `.json`.

- With one T1w per participant, use it for each EPI. Each session receives an independent T1w copy and a JSON sidecar with the matching BOLD Image ID.
- With multiple T1w images, pair by date first. Pair across dates only if exactly one EPI and one T1w remain.
- If the pairing is ambiguous, Step 3 stops before publishing any files.

## BIDS metadata

Step 3 copies the dcm2niix fields and adds `ADNISubjectID`, `ImageID` and `StudyDate` from each Step 2 filename. For example, `999_S_0001_EPI_2020-01-01_I801449` gives `999_S_0001`, `801449` and `2020-01-01`. Step 3 adds `TaskName` with value `rest` to the resting BOLD sidecar. The BOLD sidecar also records the paired T1w Image ID in `MatchedT1ImageID`. The T1w sidecar records the paired BOLD Image ID in `MatchedFMRIImageID`. A conflicting identity, date, task or matched ID stops conversion before publication.

Step 3 checks each copy before publishing the complete `Step03/` directory. The `--bids` path selects a different destination. Step 3 records the actual dataset path, conversion record and its hash in `metadata/current.json`. Step 4A updates that file when preparation succeeds.

Keep the [Step 2 originals, participant mappings and conversion records](../../🔴06-archive-merge/docs/06_00_archive.md#batch-records) with each batch.

## Participant records

Open `Step03/sourcedata/sub-999S0001.json` for the participant `999_S_0001`. The file records `SubjectID`, `BIDSSubjectID` and a `Sessions` array. Each session has a `SessionID`, a `BatchID` and two scan records named `FMRI` and `T1`. The batch name defaults to the study folder name. Use `--batch-id Batch_001` to set it explicitly.

| Scan field | Example for the first BOLD scan |
|---|---|
| `ImageID` | `801449` |
| `StudyDate` | `2020-01-01` |
| `OriginalStem` | `999_S_0001/EPI/999_S_0001_EPI_2020-01-01_I801449` |
| `BIDSStem` | `sub-999S0001/ses-EPII801449T1I902451/func/sub-999S0001_ses-EPII801449T1I902451_task-rest_bold` |
| `NiftiSHA256` | Hash of the original and copied NIfTI |
| `OriginalJSONSHA256` | Hash of the original dcm2niix JSON in the Step 2 folder |
| `BIDSJSONSHA256` | Hash of the annotated sidecar for this session |

When several sessions reuse a T1w, the original hashes agree and the BIDS JSON hashes differ because the paired BOLD ID changes. Step 4A verifies the participant files against the conversion evidence, the selected pairs and both versions of the sidecars.

## Restore names

Resolve `OriginalStem` from the input directory recorded as `original` in `Step03/sourcedata/conversion/conversion.json` and `BIDSStem` from the BIDS root. Append `.nii.gz` or `.json` to each stem to locate the files. To recover a missing Step 2 NIfTI, copy its BIDS image to the original path. Restore a missing original JSON from the participant ZIP under `original/<PTID>/` or from a Step 2 backup. Check both hashes against the participant record.

## Session layout

The BIDS subject label is the ADNI participant ID (PTID) without underscores. For example, `123_S_4567` becomes `123S4567`, so the subject directory is `sub-123S4567/`.

The session label `ses-EPII801449T1I902451` uses the EPI and T1w Image IDs read from the filenames. The colored markers identify the three IDs in the example below. Omit the markers and their annotations when copying paths.

```text
Step03/
├── dataset_description.json
└── sub-123S4567/                     🔵 Subject ID: 123S4567
    └── ses-EPII801449T1I902451/         🟠 EPI ID: 801449 · 🟣 T1w ID: 902451
        ├── func/
        │   ├── sub-123S4567_ses-EPII801449T1I902451_task-rest_bold.nii.gz
        │   └── sub-123S4567_ses-EPII801449T1I902451_task-rest_bold.json
        ├── anat/
        │   ├── sub-123S4567_ses-EPII801449T1I902451_T1w.nii.gz
        │   └── sub-123S4567_ses-EPII801449T1I902451_T1w.json
        └── sub-123S4567_ses-EPII801449T1I902451_scans.tsv
```

## Choose a revised BIDS destination

Keep the same `REPO`, `ADNI_WORK_DIR` and `PREVIOUS_STEP` as in the first conversion. Choose a new `STEP_NAME` to reuse the Step 2 inputs.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="revised-rawdata"
PREVIOUS_STEP="Step02"

"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴03-bids/code/02_00_prepare_bids.py" \
  "$ADNI_WORK_DIR" "$ADNI_WORK_DIR/$PREVIOUS_STEP" \
  --bids "$ADNI_WORK_DIR/$STEP_NAME"
```

Each destination contains its own participant files under `sourcedata/`. Earlier mappings remain in their original locations.

## Source

The DICOM inventory includes code from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
