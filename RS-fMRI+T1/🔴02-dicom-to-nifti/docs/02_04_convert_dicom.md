# Trace a conversion by Image ID

## Review source and conversion evidence

Open `conversion-audit.tsv` in the NIfTI output folder. The [converter](../code/_02_03_convert_dicom.py) checks the participant, acquisition date and series UID of every instance against the selection.

- `converted` — Check `original_nifti` and the matching JSON file.
- `missing_dicom` — Locate the selected ID under the [download root](02_02_download_images.md) and verify the `--dicom` path.
- `held` — Read `reason` and `dicom_source_dirs`. Check for conflicting identities, ambiguous dates or multiple matching directories.

If some scans fail, Step 2 returns a nonzero exit status and keeps the successful outputs. Once the audit is saved, you can run Step 3 for participants whose selected scans all converted. To recover the others, correct the input and retry in a [fresh output folder](02_00_convert_dicom.md#choose-the-input-and-output-folders).

## Review failed pairs in Excel

Step 2 creates `<STEP_NAME>_❌fail/failed_scans.xlsx` beside the conversion folder only when scans fail. With the default settings, open `Step02_dicom-to-nifti_❌fail/failed_scans.xlsx`. The folder contains just the workbook.

The report uses the pairs selected in Step 1. If two BOLD scans share a failed T1w scan, both pairs appear. If both scans in a pair failed, the error cell includes both reasons. For older selections without a pairing table, the report lists each failed scan and leaves the unknown partner ID blank.

## Inspect conversion records

Each batch has one audit at the top of its Step 2 folder. Filter by `IMAGE_ID` or `status` to review results. Keep the original TSV unchanged. Step 3 checks the rows and compares the NIfTI and JSON hashes with the files on disk.

The columns after `original_nifti` record source folders, series UID, checksums, dcm2niix version and options, and the Step 1 selection receipt. `DICOM_MANIFEST_SHA256` summarizes the source series, including the individual DICOM file hashes. Step 2 does not save individual entries or converter logs. Keep the original DICOMs if you need to inspect them later.

Keep each batch separate through Step 5. Step 6 archives each audit with its batch. For older batches, leave the existing `sourcedata/conversion/` folder intact.

[dcm2niix](https://github.com/rordenlab/dcm2niix) · [BIDS MRI specification](https://bids-specification.readthedocs.io/en/stable/modality-specific-files/magnetic-resonance-imaging-data.html) · [Stage evidence](../../support/docs/00_09_stage_evidence.md#stage-4)
