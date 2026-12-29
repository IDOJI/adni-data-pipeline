# Step 4A · Scripts

| Origin<br>🟢 statMIND<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [03_00_prepare.py](03_00_prepare.py) | **Default** · entry point | [Recover missing metadata and decide pair readiness.](#script-03-00) |
| 🟡 | [_02_29_prepare_metadata.py](_02_29_prepare_metadata.py) | **Default** · Step 4A | [Prepare and verify repaired BOLD sidecars.](#script-02-29) |
| 🟡 | [_02_28_recover_timing.py](_02_28_recover_timing.py) | **Default** · Philips timing | [Check the NFQ match and derive slice timing.](#script-02-28) |
| 🟡 | [_02_26_bind_pairs.py](bids_identity/_02_26_bind_pairs.py) | **Default** · Step 4A | [Verify the selected pairs.](#script-02-26) |
| 🟡 | [_02_20_bind_images.py](bids_identity/_02_20_bind_images.py) | **Default** · Step 4A | [Check image identity and hashes.](#script-02-20) |
| 🟡 | [_02_21_prepare_pair.py](bids_identity/_02_21_prepare_pair.py) | **Default** · Step 4B | [Prepare one isolated pair.](#script-02-21) |
| 🟡 | [_02_22_prepare_seeded_pair.py](bids_identity/_02_22_prepare_seeded_pair.py) | **Default** · Step 4B | [Apply fixed-seed settings.](#script-02-22) |
| 🟡 | [_02_23_verify_continuation.py](bids_identity/_02_23_verify_continuation.py) | **Default** · Step 4B | [Verify an interrupted run.](#script-02-23) |
| 🟢 | [_02_12_nifti_parser.py](session_qc/_02_12_nifti_parser.py) | **Default** · Step 4B | [Read BOLD headers and sidecars.](#script-02-12) |
| 🟢 | [_02_14_run_session_heuristics.py](session_qc/create_report/_02_14_run_session_heuristics.py) | **Default** · Step 4B | [Run session QC.](#script-02-14) |
| 🟢 | [_02_15_report_config.py](session_qc/create_report/scripts/_02_15_report_config.py) | **Default** · Step 4B | [Define QC column names.](#script-02-15) |
| 🟢 | [_02_16_heuristics.py](session_qc/create_report/scripts/_02_16_heuristics.py) | **Default** · Step 4B | [Check file availability and acquisition settings.](#script-02-16) |
| 🟢 | [_02_17_plots.py](session_qc/create_report/scripts/_02_17_plots.py) | **Default** · Step 4B | [Plot acquisition measures.](#script-02-17) |
| 🟢 | [_02_18_session_pipeline.py](session_qc/create_report/scripts/_02_18_session_pipeline.py) | **Default** · Step 4B | [Apply the session filters.](#script-02-18) |
| 🟡 | [_02_27_restore_phase_encoding.py](_02_27_restore_phase_encoding.py) | **Default** · Step 4A and Step 7 | [Compare phase encoding and recover missing directions.](#script-02-27) |
| 🟢 | [_02_04_insert_philips_slicetiming.py](_02_04_insert_philips_slicetiming.py) | **Default** · Philips slice timing | [Restore missing Philips slice timing.](#script-02-04) |
| 🟡 | [02_19_validate_handoff.py](02_19_validate_handoff.py) | As needed · Visit-based handoff | [Validate visit-based session lists.](#script-02-19) |
| 🟡 | [_02_24_review_continuation.py](bids_identity/_02_24_review_continuation.py) | As needed · Reviewed retry | [Review a technical retry.](#script-02-24) |

<a id="script-03-00"></a>

## [03_00_prepare.py](03_00_prepare.py)

Read the Step 1 selection and Step 3 BIDS evidence, recover missing BOLD metadata where supported and record a decision for every pair.

<a id="script-02-29"></a>

## [_02_29_prepare_metadata.py](_02_29_prepare_metadata.py)

Check the conversion records and write repaired sidecars and their evidence under `metadata/` in the binding folder.

<a id="script-02-28"></a>

## [_02_28_recover_timing.py](_02_28_recover_timing.py)

Use the recorded NFQ source to check the acquisition and recover missing Philips slice timing.

<a id="script-02-26"></a>

## [_02_26_bind_pairs.py](bids_identity/_02_26_bind_pairs.py)

Check the selection receipt, conversion records and physical files. Write the execution manifest and binding receipt.

<a id="script-02-20"></a>

## [_02_20_bind_images.py](bids_identity/_02_20_bind_images.py)

Match the participant, acquisition date, Image ID and series UID to the NIfTI and sidecar. This module also verifies earlier receipts.

<a id="script-02-21"></a>

## [_02_21_prepare_pair.py](bids_identity/_02_21_prepare_pair.py)

Recheck the binding plan and stage the verified BOLD and T1w files with their prepared sidecars in a private BIDS folder for Step 4B.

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

Compare BOLD directions with Mayo records in Step 7. Use the recorded Mayo GO/2 and MRIQC rows to recover a missing BOLD direction in Step 4A.

<a id="script-02-04"></a>

## [_02_04_insert_philips_slicetiming.py](_02_04_insert_philips_slicetiming.py)

Parse the NFQ timing values and normalize series identifiers for the recovery checks.

<a id="script-02-19"></a>

## [02_19_validate_handoff.py](02_19_validate_handoff.py)

Check retained BOLD visits and export MRIQC lists. The optional source QC check matches each EPI to the Step 1 records.

<a id="script-02-24"></a>

## [_02_24_review_continuation.py](bids_identity/_02_24_review_continuation.py)

Check the documented decision and the original pair identity before allowing a retry.
