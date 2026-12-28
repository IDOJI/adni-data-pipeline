# DICOM input layouts and conversion evidence

[Run Step 2 · Convert DICOM scans to NIfTI](../README.md#run)

<a id="download-folders"></a><a id="participant-folders"></a><a id="run"></a>

See the [Step 2 instructions](02_00_convert_dicom.md) for conversion options. Compare your folders with the [download folders](../README.md#download-folders) and [participant NIfTI layout](../README.md#participant-folders).

## Review source and conversion evidence

The Step 2 command searches recursively for each selected Image ID under the download root and converts each unique scan once. It checks the participant, one unambiguous acquisition date, and the UID of every DICOM instance against the Step 1 records. Missing series, conflicting identities or multiple matching folders are held for review.

Use the Image ID to trace a scan through `sourcedata/conversion/` inside the NIfTI output folder.

| File | What it records |
|---|---|
| `conversion-audit.tsv` | One outcome per selected Image ID. The `dicom_source_dirs` column lists matching folders. |
| `series/I<number>.log` | dcm2niix output, available if the converter ran for this series. |
| `series/I<number>.json` | The source folder, series UID, converter options and individual DICOM instance hashes for a successful conversion. |
| `conversion-hashes.csv` | The source Image ID and hashes of the converted image, JSON and DICOM record. |
| `conversion.json` | The selection receipt, converter version and hashes of the audit and conversion tables. |

For a missing or held scan, start with `reason` in the audit. If a series failed before dcm2niix ran, the audit may be the only record for that Image ID. [Review the status and retry instructions](02_00_convert_dicom.md#check-the-conversion-before-continuing).

<a id="how-an-image-id-reaches-bids"></a><a id="start-from-existing-participant-folders"></a><a id="convert-corrected-downloads"></a>

For an existing NIfTI folder or a revised BIDS destination, use the [BIDS conversion guide](../../03-bids/docs/02_00_prepare_bids.md).

## Evidence and references

[dcm2niix](https://github.com/rordenlab/dcm2niix) · [BIDS MRI specification](https://bids-specification.readthedocs.io/en/stable/modality-specific-files/magnetic-resonance-imaging-data.html) · [Stage evidence](../../support/docs/00_09_stage_evidence.md#stage-4)
