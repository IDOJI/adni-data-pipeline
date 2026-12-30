# Trace a conversion by Image ID

## Review source and conversion evidence

Open `sourcedata/conversion/conversion-audit.tsv` in the NIfTI output folder. The [converter](../code/_02_03_convert_dicom.py) checks the participant, acquisition date and series UID of every instance against the selection.

- `converted` — Check `original_nifti` and the matching JSON file.
- `missing_dicom` — Locate the selected ID under the [download root](02_02_download_images.md) and verify the `--dicom` path.
- `held` — Read `reason` and `dicom_source_dirs`. Check for conflicting identities, ambiguous dates or multiple matching directories.

Incomplete conversion returns a nonzero exit status and keeps successful outputs. Step 3 can process participants whose selected scans all converted. Correct the input and retry failed scans in a [fresh output folder](02_00_convert_dicom.md#choose-the-input-and-output-folders).

## Review failed pairs in Excel

When a scan is `held` or `missing_dicom`, Step 2 creates `<STEP_NAME>_❌fail/failed_scans.xlsx` beside the conversion folder. Each row gives the Subject ID, EPI Image ID, T1 Image ID and error message for an affected pair. If two EPIs share a failed T1w scan, both pairs appear. If both scans in a pair failed, the error message includes both reasons. For older selections without a pairing table, the report lists each failed scan and leaves the unknown partner ID blank.

## Inspect conversion records

Look under `sourcedata/conversion/`. If a series failed before dcm2niix ran, only the audit row may exist.

| File | What it records |
|---|---|
| `conversion-audit.tsv` | One outcome per selected Image ID. The `dicom_source_dirs` column lists matching folders. |
| `series/I<number>.log` | dcm2niix output, available if the converter ran for this series. |
| `series/I<number>.json` | The source folder, series UID, converter options and individual DICOM instance hashes for a successful conversion. |
| `conversion-hashes.csv` | The source Image ID and hashes of the converted image, JSON and DICOM record. |
| `conversion.json` | The selection receipt, converter version and hashes of the audit and conversion tables. |

[dcm2niix](https://github.com/rordenlab/dcm2niix) · [BIDS MRI specification](https://bids-specification.readthedocs.io/en/stable/modality-specific-files/magnetic-resonance-imaging-data.html) · [Stage evidence](../../support/docs/00_09_stage_evidence.md#stage-4)
