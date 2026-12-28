# Step 3 · Scripts

| Origin<br>🟢 statMIND<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [02_00_prepare_bids.py](02_00_prepare_bids.py) | **Default** · entry point | [Build BIDS sessions or verify pairs.](#script-02-00) |
| 🟡 | [_02_03_convert_dicom.py](_02_03_convert_dicom.py) | **Default** · Step 2 | [Convert selected DICOM series with dcm2niix.](#script-02-03) |
| 🟡 | [_02_25_original_to_bids.py](_02_25_original_to_bids.py) | **Default** · Step 3 | [Build BIDS sessions from participant folders.](#script-02-25) |
| 🟡 | [_02_26_bind_pairs.py](bids_identity/_02_26_bind_pairs.py) | **Default** · Step 3 | [Verify the selected pairs.](#script-02-26) |
| 🟡 | [_02_20_bind_images.py](bids_identity/_02_20_bind_images.py) | **Default** · Step 3 | [Check image identity and hashes.](#script-02-20) |
| 🟡 | [_02_21_prepare_pair.py](bids_identity/_02_21_prepare_pair.py) | **Default** · Step 4 | [Prepare one isolated pair.](#script-02-21) |
| 🟡 | [_02_22_prepare_seeded_pair.py](bids_identity/_02_22_prepare_seeded_pair.py) | **Default** · Step 4 | [Apply fixed-seed settings.](#script-02-22) |
| 🟡 | [_02_23_verify_continuation.py](bids_identity/_02_23_verify_continuation.py) | **Default** · Step 4 | [Verify an interrupted run.](#script-02-23) |
| 🟢 | [_02_12_nifti_parser.py](session_qc/_02_12_nifti_parser.py) | **Default** · Step 4 | [Read BOLD headers and sidecars.](#script-02-12) |
| 🟢 | [_02_14_run_session_heuristics.py](session_qc/create_report/_02_14_run_session_heuristics.py) | **Default** · Step 4 | [Run session QC.](#script-02-14) |
| 🟢 | [_02_15_report_config.py](session_qc/create_report/scripts/_02_15_report_config.py) | **Default** · Step 4 | [Define QC column names.](#script-02-15) |
| 🟢 | [_02_16_heuristics.py](session_qc/create_report/scripts/_02_16_heuristics.py) | **Default** · Step 4 | [Check file availability and acquisition settings.](#script-02-16) |
| 🟢 | [_02_17_plots.py](session_qc/create_report/scripts/_02_17_plots.py) | **Default** · Step 4 | [Plot acquisition measures.](#script-02-17) |
| 🟢 | [_02_18_session_pipeline.py](session_qc/create_report/scripts/_02_18_session_pipeline.py) | **Default** · Step 4 | [Apply the session filters.](#script-02-18) |
| 🟡 | [_02_27_restore_phase_encoding.py](_02_27_restore_phase_encoding.py) | **Default** · Step 7 comparison | [Compare phase encoding and restore missing directions on request.](#script-02-27) |
| 🟢 | [02_01_create_dicom_dir_csv.sh](02_01_create_dicom_dir_csv.sh) | As needed · DICOM inventory | [List extracted DICOM directories.](#script-02-01) |
| 🟢 | [_02_04_insert_philips_slicetiming.py](_02_04_insert_philips_slicetiming.py) | As needed · Philips slice timing | [Restore missing Philips slice timing.](#script-02-04) |
| 🟡 | [02_19_validate_handoff.py](02_19_validate_handoff.py) | As needed · Visit-based handoff | [Validate visit-based session lists.](#script-02-19) |
| 🟡 | [_02_24_review_continuation.py](bids_identity/_02_24_review_continuation.py) | As needed · Reviewed retry | [Review a technical retry.](#script-02-24) |

<a id="script-02-00"></a>

## [02_00_prepare_bids.py](02_00_prepare_bids.py)

Run `convert` to build the dataset, then `bind` to verify both images. Each command records its output for the next command.

<a id="script-02-03"></a>

## [_02_03_convert_dicom.py](_02_03_convert_dicom.py)

Match each source series to an Image ID and record the NIfTI and JSON hashes. Direct conversion to BIDS uses `convert --dicom`.

<a id="script-02-25"></a>

## [_02_25_original_to_bids.py](_02_25_original_to_bids.py)

Use the Step 1 mapping to place the selected EPI and T1w files in each session. A shared T1w appears at each paired path.

<a id="script-02-26"></a>

## [_02_26_bind_pairs.py](bids_identity/_02_26_bind_pairs.py)

Check the selection receipt, conversion records and physical files. Write the execution manifest and binding receipt.

<a id="script-02-20"></a>

## [_02_20_bind_images.py](bids_identity/_02_20_bind_images.py)

Match the participant, acquisition date, Image ID and series UID to the NIfTI and sidecar. This module also verifies earlier receipts.

<a id="script-02-21"></a>

## [_02_21_prepare_pair.py](bids_identity/_02_21_prepare_pair.py)

Recheck the binding plan and stage the verified BOLD and T1w files with their sidecars in a private BIDS folder.

<a id="script-02-22"></a>

## [_02_22_prepare_seeded_pair.py](bids_identity/_02_22_prepare_seeded_pair.py)

Check the runtime settings before preparing or running an isolated pair.

<a id="script-02-23"></a>

## [_02_23_verify_continuation.py](bids_identity/_02_23_verify_continuation.py)

Compare the saved runtime and its inputs with the binding before resuming or reusing outputs.

<a id="script-02-12"></a>

## [_02_12_nifti_parser.py](session_qc/_02_12_nifti_parser.py)

Extract the NIfTI dimensions, voxel sizes and JSON acquisition fields for the intake record.

<a id="script-02-14"></a>

## [_02_14_run_session_heuristics.py](session_qc/create_report/_02_14_run_session_heuristics.py)

Read the intake metadata CSV and export the session checks and retained subject list.

<a id="script-02-15"></a>

## [_02_15_report_config.py](session_qc/create_report/scripts/_02_15_report_config.py)

Map each acquisition measure to its column in the intake CSV.

<a id="script-02-16"></a>

## [_02_16_heuristics.py](session_qc/create_report/scripts/_02_16_heuristics.py)

Test file presence, scan depth, repetition time, duration, phase field of view and coil.

<a id="script-02-17"></a>

## [_02_17_plots.py](session_qc/create_report/scripts/_02_17_plots.py)

Plot scan depth, repetition time and duration for the session report.

<a id="script-02-18"></a>

## [_02_18_session_pipeline.py](session_qc/create_report/scripts/_02_18_session_pipeline.py)

Run the checks in groups and report which sessions passed or failed each group.

<a id="script-02-27"></a>

## [_02_27_restore_phase_encoding.py](_02_27_restore_phase_encoding.py)

Compare BOLD directions with Mayo records in Step 7. In Step 3, `--mayo-qc` requests a repair for missing directions during fresh conversion.

<a id="script-02-01"></a>

## [02_01_create_dicom_dir_csv.sh](02_01_create_dicom_dir_csv.sh)

Inventory the subject, series, date and Image ID folders under one extracted ADNI directory.

<a id="script-02-04"></a>

## [_02_04_insert_philips_slicetiming.py](_02_04_insert_philips_slicetiming.py)

Use the matching Step 1 NFQ table with `--philips-nfq` during conversion. Check the series and slice timing against the image.

<a id="script-02-19"></a>

## [02_19_validate_handoff.py](02_19_validate_handoff.py)

Check retained BOLD visits and export MRIQC lists. The optional source QC check matches each EPI to the Step 1 records.

<a id="script-02-24"></a>

## [_02_24_review_continuation.py](bids_identity/_02_24_review_continuation.py)

Check the documented decision and the original pair identity before allowing a retry.
