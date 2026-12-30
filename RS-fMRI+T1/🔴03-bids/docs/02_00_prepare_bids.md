# 🟥 Step 3 · EPI–T1w pairing rules

## Use the recorded pairs

Step 3 reads the Step 1 selection receipt and checks each participant, modality, Image ID and acquisition date against the Step 2 files. It keeps the selected EPI–T1w pairs, including pairs acquired on different days. Each participant mapping records the selected pairs and the selection receipt path and hash for Step 4A.

## Incomplete participants

Step 3 checks the conversion audit even when a participant has no folder in Step 2. A single `held` or `missing_dicom` scan excludes that participant from BIDS, including all successful visits. Other participants can proceed. If every participant is excluded, Step 3 stops before creating a BIDS dataset. Review the [Step 2 failure report](../../🔴02-dicom-to-nifti/docs/02_04_convert_dicom.md#review-failed-pairs-in-excel) for the affected pairs and errors. Step 3 does not create a separate failure workbook.

## Pair scans by filename

When no verified selection is available, Step 3 can still organize images using the acquisition dates in the filenames. These rules alone cannot approve scans for preprocessing.

- **One T1w** pairs with every EPI for that participant, even across dates.
- **Multiple T1w scans** must have distinct dates. Each EPI pairs with the T1w acquired on the same day. Several EPIs can share that T1w.
- **Unmatched scans** can pair across dates only when exactly one EPI and one unused T1w remain.

For example, if the EPIs are from January 1 and 3 and the T1w scans are from January 1 and 4, Step 3 first pairs the January 1 scans. It then pairs the January 3 EPI with the January 4 T1w.

## When pairing stops

Step 3 stops if the files disagree with the verified selection. When pairing by filename, it stops if either scan type is missing, two T1w scans share a date or any scans remain unmatched.

Each NIfTI image needs a JSON file with the same filename stem. The filename must match the participant and scan folders. Step 3 also stops if the JSON conflicts with the scan identity, date, task or paired Image ID.

## BIDS sessions

Each pair gets its own session. When two EPIs share a T1w, each session gets a copy of the same T1w image. The T1w JSON in each session records that session’s EPI Image ID.

[![Step 3 copies each EPI–T1w pair into a BIDS session and records the paths and hashes for each participant.](../../../.github/diagrams/02_00_code_conversion.png)](../../../.github/diagrams/02_00_code_conversion.png)

[Mermaid source](../../../.github/diagrams/02_00_code_conversion.mmd) · [Step 3 output](../README.md#output)

The DICOM inventory script comes from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
