# 🟥 Step 3 · BOLD–T1w pairing rules

## Use the recorded pairs

Step 3 reads the verified scan list and BOLD–T1w pairs in each Step 2 `<PTID>_conversion.json` or earlier `subject.json`. It checks each participant, modality, Image ID, acquisition date, series UID and file hash. If `conversion-audit.tsv` is present, it must agree with the participant records. The original pairs remain intact across acquisition dates and when two BOLD scans share a T1w scan.

Step 3 can run from the complete Step 2 participant folders alone. It does not reopen the original clinical CSVs or DICOM files. A new Step 1 selection in the same study cannot replace the pairs in those records. Step 3 writes the available selection evidence and the dataset description into the [participant mapping](02_03_bids_output.md#participant-mapping).

For older conversions and standalone imports without recorded pairs, Step 3 can use an existing selection manifest and its candidate, download and mapping tables. It checks the files used for pairing. If no mapping is available, it uses the filename rules below.

## Incomplete participants

Step 3 checks the audit even when a participant has no folder in Step 2. A single `held` or `missing_dicom` scan excludes that participant from BIDS, including any successful visits. Other participants can proceed.

If every participant is excluded, Step 3 stops before creating a BIDS dataset. Review the [Excel report from Step 2](../../🔴02-dicom-to-nifti/docs/02_04_convert_dicom.md#review-failed-pairs-in-excel) to find the affected Image IDs and error messages.

## Pair scans by filename

Without a verified mapping, Step 3 uses the participant ID and acquisition dates in the filenames. For each BOLD scan, it considers only T1w scans from that participant in the current input folder.

1. Find the smallest absolute difference in calendar days. A same-day T1w takes priority.
2. Accept a unique closest T1w up to 28 days earlier or later, including when only one T1w exists. Several BOLD scans can share it.
3. Skip the BOLD scan if no T1w qualifies or two or more T1w scans tie for the closest date. The terminal lists the Image ID and reason. Other BOLD scans from that participant can still proceed.

For a BOLD scan acquired on January 29, both January 1 and February 26 are 28 days away. Either alone qualifies. If both are present and there is no closer T1w, Step 3 skips the BOLD scan.

To change the window, append `--max-pair-days N` to the [Step 3 command](../README.md#run). Use a nonnegative integer. Zero allows same-day pairs only. This option never changes verified Step 1 pairs. Step 6 preserves the batch’s pairings when combining studies.

<a id="review-unmatched-epis-in-excel"></a>

## Review unmatched BOLD scans in Excel

Open `<STEP_NAME>_❌fail/failed_scans.xlsx` beside the BIDS output. `EPI Image ID` and `EPI Date` identify the BOLD scan and its acquisition date. The workbook has one row per BOLD scan that Step 3 could not pair by date. Step 3 leaves the original files in place.

| Subject ID | EPI Image ID | EPI Date | Candidate T1 ID | T1 Date | Δ Days | Error Message |
|---|---|---|---|---|---|---|
| 999_S_0001 | I801449 | 2020-01-01 | I902451 | 2020-02-15 | +45 | No T1w within 28 days of the EPI. |
| 999_S_0002 | I801450 | 2020-03-01 | | | | No T1w available for this participant. |
| 999_S_0003 | I801451 | 2020-05-10 | I902453, I902454 | 2020-05-09, 2020-05-11 | -1, +1 | Tied nearest T1w scans at 1 day: I902453, I902454. |

**Δ Days** equals the T1w date minus the BOLD acquisition date. The closest T1w appears even when it falls outside the window. Tied IDs, dates and intervals appear in matching order. If the participant has no T1w, all three candidate cells are empty.

The workbook omits participants already excluded by the Step 2 conversion audit. Step 3 keeps that [Step 2 report](../../🔴02-dicom-to-nifti/docs/02_04_convert_dicom.md#review-failed-pairs-in-excel) separate. Choose a fresh output name for a retry to preserve earlier reports.

## When pairing stops

Step 3 stops without publishing a dataset if no pairs remain. If a verified selection conflicts with the inputs, Step 3 stops and requires you to resolve the conflict.

Each NIfTI image needs a JSON file with the same filename stem. The filename must match the participant and scan folders. Step 3 also stops if the JSON conflicts with the scan identity, date, task or paired Image ID.

## BIDS sessions

Each pair gets its own session. When two BOLD scans share a T1w, each session gets a copy of the same T1w image. The T1w JSON in each session records that session’s BOLD scan ID.

[![Step 3 copies each BOLD–T1w pair into a BIDS session and records the paths and hashes for each participant.](../../../.github/diagrams/02_00_code_conversion.png)](../../../.github/diagrams/02_00_code_conversion.png)

[Mermaid source](../../../.github/diagrams/02_00_code_conversion.mmd) · [Step 3 output](../README.md#output)

The DICOM inventory script comes from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
