# 🟥 Step 4B · Internal files

## 🟩 Sessionwise preprocessing

| Script | Description |
|---|---|
| [_03_01_imaging.py](sessionwise_preprocessing/_03_01_imaging.py) | Schedule a participant’s sessions, check intake and publish verified outputs. |
| [_03_02_make_source_manifest.py](sessionwise_preprocessing/_03_02_make_source_manifest.py) | Record the input NIfTI and JSON hashes for each BOLD–T1w pair. |
| [_03_04_run_session.py](sessionwise_preprocessing/_03_04_run_session.py) | Build and run the MRIQC and fMRIPrep container commands. |
| [_03_05_observe_session.py](sessionwise_preprocessing/_03_05_observe_session.py) | Recover logs and exit status when a runner loses contact with a container. |

## 🟩 Pair identity and continuation

| Script | Description |
|---|---|
| [_02_21_prepare_pair.py](bids_identity/_02_21_prepare_pair.py) | Isolate the selected scans and sidecars in a private BIDS dataset. |
| [_02_23_verify_continuation.py](bids_identity/_02_23_verify_continuation.py) | Compare saved inputs, settings and execution evidence before resuming a run. |
| [_02_24_review_continuation.py](bids_identity/_02_24_review_continuation.py) | Check the reviewed retry decision against the original pair. |

## 🟩 Session intake

| Script | Description |
|---|---|
| [_02_12_nifti_parser.py](session_qc/_02_12_nifti_parser.py) | Extract NIfTI dimensions, voxel sizes and acquisition metadata. |
| [_02_14_run_session_heuristics.py](session_qc/create_report/_02_14_run_session_heuristics.py) | Read the intake table and write session checks and the retained subject list. |
| [_02_15_report_config.py](session_qc/create_report/scripts/_02_15_report_config.py) | Map acquisition measures to intake columns. |
| [_02_16_heuristics.py](session_qc/create_report/scripts/_02_16_heuristics.py) | Check file availability, scan depth, repetition time, duration, phase field of view and coil. |
| [_02_17_plots.py](session_qc/create_report/scripts/_02_17_plots.py) | Plot acquisition measures for the session report. |
| [_02_18_session_pipeline.py](session_qc/create_report/scripts/_02_18_session_pipeline.py) | Apply grouped checks and record which sessions pass each group. |

## 🟩 Registration logging

| Script | Description |
|---|---|
| [03_18_ants_registration](diagnostics/03_18_ants_registration) | Forward ANTs registration arguments and capture the verbose trace. |

[Script index](../README.md)
