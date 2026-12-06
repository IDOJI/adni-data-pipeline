| Origin<br>🟢 statMIND<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [02_00_prepare_bids.py](02_00_prepare_bids.py) | **Default** · entry point | [Convert DICOM series into participant folders, build BIDS and verify BOLD–T1w pairs.](../docs/02_00_prepare_bids.md#script-02-00) |
| 🟡 | [02_03_convert_dicom.py](02_03_convert_dicom.py) | **Default** | [Convert selected series with dcm2niix and record image IDs and file hashes.](../docs/02_00_prepare_bids.md#script-02-03) |
| 🟡 | [02_20_bind_images.py](bids_identity/02_20_bind_images.py) | **Default** | [Match selected image IDs and hashes to BIDS files and write the verification receipt.](../docs/02_00_prepare_bids.md#script-02-20) |
| 🟡 | [02_21_prepare_pair.py](bids_identity/02_21_prepare_pair.py) | **Default** · stage 03 | [Verify one BOLD–T1w pair and prepare its isolated BIDS dataset.](../docs/02_00_prepare_bids.md#script-02-21) |
| 🟡 | [02_22_prepare_seeded_pair.py](bids_identity/02_22_prepare_seeded_pair.py) | **Default** · stage 03 | [Require fixed-seed settings when preparing or running an isolated pair.](../docs/02_00_prepare_bids.md#script-02-22) |
| 🟡 | [02_23_verify_continuation.py](bids_identity/02_23_verify_continuation.py) | **Default** · stage 03 | [Verify an existing pair’s inputs and runtime before resuming or reusing its outputs.](../docs/02_00_prepare_bids.md#script-02-23) |
| 🟡 | [02_25_original_to_bids.py](02_25_original_to_bids.py) | **Default** | [Organize selected participant NIfTI/JSON pairs as BIDS.](../docs/02_00_prepare_bids.md#script-02-25) |
| 🟢 | [02_01_create_dicom_dir_csv.sh](02_01_create_dicom_dir_csv.sh) | As needed · DICOM inventory | [List downloaded DICOM directories in a CSV for review.](../docs/02_00_prepare_bids.md#script-02-01) |
| 🟢 | [02_02_make_subject_list_for_conversions.sh](02_02_make_subject_list_for_conversions.sh) | As needed · Clinica | [List participants with extracted DICOMs for Clinica conversion.](../docs/02_00_prepare_bids.md#script-02-02) |
| 🟢 | [02_04_insert_philips_slicetiming.py](02_04_insert_philips_slicetiming.py) | As needed · Philips slice timing | [Fill missing Philips BOLD slice timings from matched ADNI acquisition records.](../docs/02_00_prepare_bids.md#script-02-04) |
| 🟢 | [02_05_build_mastersheet.py](post_clinica_qc/create_mastersheet/02_05_build_mastersheet.py) | As needed · Clinica | [Combine DICOM, NIfTI and sidecar metadata for optional Clinica conversion review.](../docs/02_00_prepare_bids.md#script-02-05) |
| 🟢 | [02_06_dicom_fields.py](post_clinica_qc/create_mastersheet/config/02_06_dicom_fields.py) | As needed · Clinica | [Define the DICOM tags used in the Clinica review table.](../docs/02_00_prepare_bids.md#script-02-06) |
| 🟢 | [02_07_anchors.py](post_clinica_qc/create_mastersheet/parsers/02_07_anchors.py) | As needed · Clinica | [Keep the latest Clinica conversion record for each participant and visit.](../docs/02_00_prepare_bids.md#script-02-07) |
| 🟢 | [02_08_path_strategy.py](post_clinica_qc/create_mastersheet/parsers/path_strategies/02_08_path_strategy.py) | As needed · Clinica | [Define how to read conversion records and locate their BIDS files.](../docs/02_00_prepare_bids.md#script-02-08) |
| 🟢 | [02_09_default_flat.py](post_clinica_qc/create_mastersheet/parsers/path_strategies/02_09_default_flat.py) | As needed · Clinica | [Locate BIDS images and sidecars from a shared Clinica conversion directory.](../docs/02_00_prepare_bids.md#script-02-09) |
| 🟢 | [02_10_per_subject.py](post_clinica_qc/create_mastersheet/parsers/path_strategies/02_10_per_subject.py) | As needed · Clinica | [Locate BIDS images and sidecars from per-participant Clinica conversion directories.](../docs/02_00_prepare_bids.md#script-02-10) |
| 🟢 | [02_11_dicom_parser.py](post_clinica_qc/create_mastersheet/parsers/02_11_dicom_parser.py) | As needed · Clinica | [Read acquisition fields from DICOM headers for the review table.](../docs/02_00_prepare_bids.md#script-02-11) |
| 🟢 | [02_12_nifti_parser.py](post_clinica_qc/create_mastersheet/parsers/02_12_nifti_parser.py) | As needed · Clinica | [Read NIfTI headers and JSON sidecars for the review table.](../docs/02_00_prepare_bids.md#script-02-12) |
| 🟢 | [02_13_structural_probe.py](post_clinica_qc/create_mastersheet/parsers/02_13_structural_probe.py) | As needed · Clinica | [Find structural images and record their dimensions and voxel sizes.](../docs/02_00_prepare_bids.md#script-02-13) |
| 🟢 | [02_14_run_session_heuristics.py](post_clinica_qc/create_report/02_14_run_session_heuristics.py) | As needed · Clinica | [Run Clinica session checks and export retained sessions and missing-file lists.](../docs/02_00_prepare_bids.md#script-02-14) |
| 🟢 | [02_15_report_config.py](post_clinica_qc/create_report/scripts/02_15_report_config.py) | As needed · Clinica | [Map session QC fields to columns in the Clinica review table.](../docs/02_00_prepare_bids.md#script-02-15) |
| 🟢 | [02_16_heuristics.py](post_clinica_qc/create_report/scripts/02_16_heuristics.py) | As needed · Clinica | [Define filters for scan duration, acquisition settings and missing files.](../docs/02_00_prepare_bids.md#script-02-16) |
| 🟢 | [02_17_plots.py](post_clinica_qc/create_report/scripts/02_17_plots.py) | As needed · Clinica | [Plot acquisition measures such as repetition time, scan depth and duration.](../docs/02_00_prepare_bids.md#script-02-17) |
| 🟢 | [02_18_session_pipeline.py](post_clinica_qc/create_report/scripts/02_18_session_pipeline.py) | As needed · Clinica | [Apply QC filters in phases and summarize which sessions pass each phase.](../docs/02_00_prepare_bids.md#script-02-18) |
| 🟡 | [02_19_validate_handoff.py](02_19_validate_handoff.py) | As needed · Clinica | [Validate the Clinica session list and export MRIQC input lists.](../docs/02_00_prepare_bids.md#script-02-19) |
| 🟡 | [02_24_review_continuation.py](bids_identity/02_24_review_continuation.py) | As needed · Reviewed retry | [Authorize a documented technical retry for a pair flagged for protocol review.](../docs/02_00_prepare_bids.md#script-02-24) |

| Settings and dependencies | Use | Role |
|---|---|---|
| [requirements.txt](post_clinica_qc/requirements.txt) | As needed | Clinica review dependencies included in the shared setup. |
