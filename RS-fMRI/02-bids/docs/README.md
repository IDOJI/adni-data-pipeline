# 🟥 02 · Convert DICOM scans to BIDS

## 🟩 Documents

| Document | Contents |
|---|---|
| [02_00_prepare_bids.md](02_00_prepare_bids.md) | Convert selected DICOMs, verify BOLD–T1w pairs and locate the binding receipt. |
| [02_02_download_images.md](02_02_download_images.md) | Export IDA collections and download the selected images and supporting study files. |
| [02_03_inventory_dicom.md](02_03_inventory_dicom.md) | Create an optional inventory of DICOM directories and a participant list. |
| [02_04_convert_dicom.md](02_04_convert_dicom.md) | Convert selected DICOM series to participant EPI/T1 folders, then organize those images as BIDS. |
| [02_05_restore_philips_slice_timing.md](02_05_restore_philips_slice_timing.md) | Restore missing Philips BOLD slice timings from matching NFQ records. |
| [02_06_review_clinica_conversion.md](02_06_review_clinica_conversion.md) | Review historical Clinica conversions using a metadata table and session QC checks. |
| [02_07_validate_session_lists.md](02_07_validate_session_lists.md) | Check retained Clinica sessions against source QC and generate MRIQC input lists. |
| [02_08_verify_image_pairs.md](02_08_verify_image_pairs.md) | Verify pair identities, hashes and headers, then prepare one isolated pair for preprocessing. |
| [02_09_code_relationships.md](02_09_code_relationships.md) | BIDS preparation script roles, outputs and call diagrams. |
