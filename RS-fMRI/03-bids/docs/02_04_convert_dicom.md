# DICOM input layouts and conversion evidence

[Run Step 2 · Convert DICOM scans to NIfTI](../../02-dicom-to-nifti/README.md#run)

<a id="download-folders"></a><a id="participant-folders"></a><a id="run"></a>

See the Step 2 guide for the [download folders](../../02-dicom-to-nifti/README.md#download-folders) and [participant NIfTI layout](../../02-dicom-to-nifti/README.md#participant-folders).

## Review source and conversion evidence

`nifti` searches recursively for each selected Image ID under the download root and converts each unique scan once. It checks the participant, one unambiguous acquisition date, and the UID of every DICOM instance against the Step 1 records. Missing series, conflicting identities or multiple matching folders are held for review.

Inspect `sourcedata/conversion/conversion-audit.tsv` in the NIfTI output folder. The `dicom_source_dirs` column lists the matching DICOM folders. The adjacent `series/` records contain the instance hashes. An incomplete download returns a nonzero exit status and retains the successfully converted scans. Use a fresh NIfTI folder after correcting the input.

<a id="how-an-image-id-reaches-bids"></a><a id="start-from-existing-participant-folders"></a><a id="convert-corrected-downloads"></a>

For an existing NIfTI folder or a revised BIDS destination, use the [BIDS conversion guide](02_00_prepare_bids.md).

## Evidence and references

[dcm2niix](https://github.com/rordenlab/dcm2niix) · [BIDS MRI specification](https://bids-specification.readthedocs.io/en/stable/modality-specific-files/magnetic-resonance-imaging-data.html) · [Stage evidence](../../support/docs/00_09_stage_evidence.md#stage-4)
