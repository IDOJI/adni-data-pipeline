# Trace a conversion by Image ID

## Review source and conversion evidence

Step 1 checks the raw CSVs during selection. The [Step 2 converter](../code/_02_03_convert_dicom.py) uses `07.run-manifest.json` to verify the candidate table, download list and, when available, the pairing table before and after conversion. It skips the original CSVs and unrelated Step 1 files.

1. For each selected Image ID, Step 2 looks for exactly one matching folder under `3.downloaded-dcm/`. It checks the participant and date in the path, the MR series UID and unique SOP instance UIDs. It also checks recognizable patient IDs, DICOM dates and Image IDs in filenames when available. Unselected downloads stay out of the output.
2. Each series must produce one NIfTI and one JSON sidecar. Step 2 checks the metadata, 3D T1w or 4D BOLD dimensions and a positive BOLD repetition time. It reads the full gzip stream to check its checksum and verifies that the file contains the voxel data declared in the header.
3. For ordinary images, the DICOM matrix and frames per volume must match the three NIfTI spatial dimensions in any axis order. For mosaics, each tiled frame must correspond to one volume. Padding prevents a direct comparison of tiled and reconstructed dimensions. If the DICOM specifies the number of temporal positions, it must match the volume count.
4. Step 2 checks the source files again for changes during conversion and verifies the output hashes before saving the results. These checks establish identity and structural consistency. They do not compare individual voxel values.

Open `conversion-audit.tsv` in the NIfTI output folder and check each selected Image ID.

- `converted` — Check `original_nifti` and the matching JSON file.
- `missing_dicom` — Locate the selected ID under the [download root](02_02_download_images.md) and verify the `--dicom` path.
- `held` — Read `reason` and `dicom_source_dirs`. Check for conflicting identities, ambiguous dates or multiple matching directories.

If some scans fail, Step 2 returns a nonzero exit status and keeps the successful outputs. Once the audit is saved, you can run Step 3 for participants whose selected scans all converted. To recover the others, correct the input and retry in a [fresh output folder](02_00_convert_dicom.md#choose-the-input-and-output-folders).

## Review failed pairs in Excel

Step 2 creates `<STEP_NAME>_❌fail/failed_scans.xlsx` beside the conversion folder only when scans fail. With the default settings, open `Step02_dicom-to-nifti_❌fail/failed_scans.xlsx`.

The report uses the pairs selected in Step 1. If two BOLD scans share a failed T1w scan, both pairs appear. If both scans in a pair failed, the error cell includes both reasons. For older selections without a pairing table, the report lists each failed scan and leaves the unknown partner ID blank.

## Inspect conversion records

Open `<PTID>/<PTID>_conversion.json` and look up a converted Image ID under `conversion_checks` to compare `instances`, `dicom` and `nifti_shape`.

The Step 2 folder contains one audit for the run. Filter by `IMAGE_ID` or `status` to review results. Keep the original TSV unchanged. Step 3 checks the rows and compares the NIfTI and JSON hashes with the files on disk.

The columns after `original_nifti` record source folders, series UID, checksums, dcm2niix version and options, and the Step 1 selection receipt. `DICOM_MANIFEST_SHA256` summarizes the source series, including the individual DICOM file hashes. Step 2 does not save individual entries or converter logs. Keep the original DICOMs if you need to inspect them later.

Keep the participant records with the images. For older conversions, leave the existing `sourcedata/conversion/` folder intact.

[dcm2niix](https://github.com/rordenlab/dcm2niix) · [BIDS MRI specification](https://bids-specification.readthedocs.io/en/stable/modality-specific-files/magnetic-resonance-imaging-data.html) · [Stage evidence](../../support/docs/00_09_stage_evidence.md#stage-4)
