# 🟥 Step 3 · Restore the original files

## Find the original path

Open `sub-<id>/sub-<id>_mapping.json` in the [BIDS dataset](../README.md#output). In `Sessions`, find the `FMRI` or `T1` record with the missing scan’s `ImageID`.

Join the session’s `Source.Step2Root` with the scan’s `OriginalStem`. Append `.nii.gz` for the image or `.json` for the original metadata.

## Restore the missing file

- To recover the **NIfTI image**, append `.nii.gz` to `BIDSStem` under the BIDS folder. Copy that image to the original path.
- To recover the **original JSON**, use your Step 2 backup. If the [participant’s ZIP](../../🔴06-archive-merge/docs/06_00_archive.md#batch-records) includes the originals, extract `original/<OriginalStem>.json`. The BIDS JSON contains extra fields added by Step 3.

Before copying, compare the file’s SHA-256 hash with `NiftiSHA256` for an image or `OriginalJSONSHA256` for the original JSON. If the hashes differ, use another backup.
