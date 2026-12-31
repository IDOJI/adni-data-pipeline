# 🟥 Step 3 · BIDS output

The [Step 3 output example](../README.md#output) shows two participants. Each session contains one resting-state BOLD image and its paired T1w image. Both images have a JSON sidecar with the same filename stem.

## 🟩 Naming rules

| Field | Step 2 | BIDS name or location |
|---|---|---|
| Subject ID | `999_S_0001` | `sub-999S0001` |
| Session | BOLD scan `I801449` + T1w `I902451` | `ses-EPII801449T1I902451` |
| Resting-state BOLD fMRI | `EPI/` | `func/…_task-rest_bold` |
| T1-weighted MRI | `T1/` | `anat/…_T1w` |
| Scan date | `2020-01-01` | Recorded as `StudyDate` in each sidecar |

If two BOLD scans share a T1w, each session contains its own copy of that T1w image. The session names differ because they include the BOLD scan’s Image ID.

## 🟩 Image JSON files

The [BOLD example](../README.md#output) shows five fields from the [Step 2 JSON](../README.md#input-json) followed by five fields that Step 3 adds. The T1w sidecar describes the anatomical scan and links back to the BOLD scan.

Step 3 reads three fields from each Step 2 filename and stores them as strings in both the BOLD and T1w JSON files.

- `ADNISubjectID` identifies the participant in ADNI.
- `ImageID` identifies the scan without the leading `I`.
- `StudyDate` gives the acquisition date of that scan.

- `TaskName` is `"rest"` for resting-state BOLD.
- `MatchedT1ImageID` in the BOLD JSON identifies the paired T1w scan (`"902451"`).
- `MatchedFMRIImageID` in the T1w JSON identifies the paired BOLD scan (`"801449"`).

The image JSON holds acquisition metadata, including the series UID when available. Step 4A uses the selection and QC records stored in the participant mapping to prepare separate JSON copies for scans with verified repairs. The Step 3 participant mapping retains the original BIDS hashes. Without verified selection records, Step 3 can organize scans, but Step 4A cannot approve them.

## 🟩 Dataset description

Step 3 stores the dataset name, BIDS version, dataset type and generator only in the checksummed `dataset_description` field of each `sub-*/sub-*_mapping.json`. It creates no root `dataset_description.json`. The participant folders follow BIDS naming conventions. A standalone BIDS dataset also requires a root description. [Step 6](../../🔴06-archive-merge/README.md#output) creates one when merging participant archives.

## 🟩 Participant mapping

Each participant has one mapping file, such as `sub-999S0001_mapping.json`. It links each BIDS session to the original scans and records the file hashes used to verify the copies. Step 3 no longer writes a separate `subject.json`.

For an older two-file output, keep `subject.json` and the original mapping together. Later steps check both files. A legacy mapping without selection evidence still supports direct Step 4B input and backup. Do not mix an old `subject.json` with a new mapping.

| Field | Meaning |
|---|---|
| `mapping_version` | Version 2 combines the session list and participant evidence. |
| `dataset_description` | The BIDS description for this participant’s source dataset. |
| `selection` | This participant’s Step 1 evidence, or `null` when unavailable. |
| `record_sha256` | Checksum of all other mapping fields, including scan and sidecar hashes. |
| `SubjectID` and `BIDSSubjectID` | The participant’s ADNI ID (`999_S_0001`) and BIDS folder name (`sub-999S0001`). |
| `Sessions` | An array with one entry per BOLD–T1w pair. |
| `SessionID` and `BatchID` | The BIDS session folder and the name of the study folder for that batch. |
| `Source.Step2Root` | The path to the Step 2 folder. |
| `Source.SelectionReceipt` and `Source.SelectionSHA256` | The path and hash of the Step 1 selection record, when available. |
| `FMRI` and `T1` | The two scans in the session, each with its own `ImageID` and `StudyDate`. |
| `OriginalStem` and `BIDSStem` | Paths without extensions. The first is relative to the Step 2 folder and the second to the BIDS folder. |
| `NiftiSHA256` | The hash shared by the original and copied NIfTI image. |
| `OriginalJSONSHA256` and `BIDSJSONSHA256` | The hashes of the Step 2 and Step 3 JSON files for that scan. |
| `DICOMManifestSHA256` | The hash of the DICOM file list, when available. |

## 🟩 Checks before publication

Step 3 reads each staged session back from disk. It compares the NIfTI SHA-256 with the original Step 2 file, checks the BIDS path against the expected participant, session and modality, and compares the sidecar with the original metadata plus the expected BIDS fields. It also checks each mapping’s checksum and dataset description, reciprocal Image IDs, participant mapping and file inventory. A missing, extra, altered or incorrectly paired file stops publication.

## 🟩 Missing scans and participants

If a BOLD scan has no unique T1w match, open [`Step03_BIDS_❌fail/failed_scans.xlsx`](02_00_prepare_bids.md#review-unmatched-epis-in-excel) beside the BIDS folder. Each row shows one skipped BOLD scan, its nearest T1w candidates, the acquisition dates, the signed gaps in days and the reason. A custom `STEP_NAME="Step03"` gives you `Step03_❌fail/failed_scans.xlsx`.

Step 3 creates this folder only for unmatched BOLD scans. If every BOLD scan fails to match, Step 3 saves the workbook and stops without publishing BIDS. Otherwise, matched pairs proceed. [Step 7](../../🔴07-quality-control/docs/06_00_review_cohort.md#cross-date-pairs) reports successful pairs acquired on different dates.

If a participant is missing from BIDS, check the [Step 2 failure report](../../🔴02-dicom-to-nifti/docs/02_04_convert_dicom.md#review-failed-pairs-in-excel). A single `held` or `missing_dicom` scan excludes all visits for that participant.
