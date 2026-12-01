# 🟥 02 · BIDS preparation code

[Run BIDS preparation](../README.md#set-the-bids-path)

## 🟩 Code relationships

Solid arrows show code dependencies. Dotted arrows show file handoffs.

### 🟨 Conversion and binding

[![02_00 dispatches convert or bind. Inventory and Philips timing scripts are separate commands.](../../../.github/diagrams/02_00_code_conversion.png)](../../../.github/diagrams/02_00_code_conversion.png)

[Mermaid source](../../../.github/diagrams/02_00_code_conversion.mmd)

### 🟨 Stage 03 pair preparation

[![Stage 03 uses fixed-seed pair preparation and continuation checks. Both use the BIDS identity verifier.](../../../.github/diagrams/02_00_code_pair_runtime.png)](../../../.github/diagrams/02_00_code_pair_runtime.png)

[Mermaid source](../../../.github/diagrams/02_00_code_pair_runtime.mmd)

### 🟨 Optional Clinica conversion review

[![The mastersheet command reads Clinica records, DICOMs and structural images and writes the CSV for session review.](../../../.github/diagrams/02_00_code_clinica.png)](../../../.github/diagrams/02_00_code_clinica.png)

[Mastersheet Mermaid source](../../../.github/diagrams/02_00_code_clinica.mmd)

[![Session review calls the QC filters and plots. The retained sessions feed handoff validation.](../../../.github/diagrams/02_00_code_clinica_report.png)](../../../.github/diagrams/02_00_code_clinica_report.png)

[Session review Mermaid source](../../../.github/diagrams/02_00_code_clinica_report.mmd)

## 🟩 Scripts

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project

| Origin | Script | Role |
|:---:|---|---|
| 🟡 | [02_00_prepare_bids.py](02_00_prepare_bids.py) | Convert selected DICOM series to BIDS or verify BOLD–T1w pairs in existing BIDS. |
| 🟢 | [02_01_create_dicom_dir_csv.sh](02_01_create_dicom_dir_csv.sh) | List downloaded DICOM directories in a CSV for review. |
| 🟢 | [02_02_make_subject_list_for_conversions.sh](02_02_make_subject_list_for_conversions.sh) | List participants with extracted DICOMs for Clinica conversion. |
| 🟡 | [02_03_convert_dicom.py](02_03_convert_dicom.py) | Convert selected series with dcm2niix and record image IDs and file hashes. |
| 🟢 | [02_04_insert_philips_slicetiming.py](02_04_insert_philips_slicetiming.py) | Fill missing Philips BOLD slice timings from matched ADNI acquisition records. |
| 🟢 | [02_05_build_mastersheet.py](post_clinica_qc/create_mastersheet/02_05_build_mastersheet.py) | Combine DICOM, NIfTI and sidecar metadata for optional Clinica conversion review. |
| 🟢 | [02_06_dicom_fields.py](post_clinica_qc/create_mastersheet/config/02_06_dicom_fields.py) | Define the DICOM tags used in the Clinica review table. |
| 🟢 | [02_07_anchors.py](post_clinica_qc/create_mastersheet/parsers/02_07_anchors.py) | Keep the latest Clinica conversion record for each participant and visit. |
| 🟢 | [02_08_path_strategy.py](post_clinica_qc/create_mastersheet/parsers/path_strategies/02_08_path_strategy.py) | Define how to read conversion records and locate their BIDS files. |
| 🟢 | [02_09_default_flat.py](post_clinica_qc/create_mastersheet/parsers/path_strategies/02_09_default_flat.py) | Locate BIDS images and sidecars from a shared Clinica conversion directory. |
| 🟢 | [02_10_per_subject.py](post_clinica_qc/create_mastersheet/parsers/path_strategies/02_10_per_subject.py) | Locate BIDS images and sidecars from per-participant Clinica conversion directories. |
| 🟢 | [02_11_dicom_parser.py](post_clinica_qc/create_mastersheet/parsers/02_11_dicom_parser.py) | Read acquisition fields from DICOM headers for the review table. |
| 🟢 | [02_12_nifti_parser.py](post_clinica_qc/create_mastersheet/parsers/02_12_nifti_parser.py) | Read NIfTI headers and JSON sidecars for the review table. |
| 🟢 | [02_13_structural_probe.py](post_clinica_qc/create_mastersheet/parsers/02_13_structural_probe.py) | Find structural images and record their dimensions and voxel sizes. |
| 🟢 | [02_14_run_session_heuristics.py](post_clinica_qc/create_report/02_14_run_session_heuristics.py) | Run Clinica session checks and export retained sessions and missing-file lists. |
| 🟢 | [02_15_report_config.py](post_clinica_qc/create_report/scripts/02_15_report_config.py) | Map session QC fields to columns in the Clinica review table. |
| 🟢 | [02_16_heuristics.py](post_clinica_qc/create_report/scripts/02_16_heuristics.py) | Define filters for scan duration, acquisition settings and missing files. |
| 🟢 | [02_17_plots.py](post_clinica_qc/create_report/scripts/02_17_plots.py) | Plot acquisition measures such as repetition time, scan depth and duration. |
| 🟢 | [02_18_session_pipeline.py](post_clinica_qc/create_report/scripts/02_18_session_pipeline.py) | Apply QC filters in phases and summarize which sessions pass each phase. |
| 🟡 | [02_19_validate_handoff.py](02_19_validate_handoff.py) | Validate the Clinica session list and export MRIQC input lists. |
| 🟡 | [02_20_bind_images.py](bids_identity/02_20_bind_images.py) | Match selected image IDs and hashes to BIDS files and write the verification receipt. |
| 🟡 | [02_21_prepare_pair.py](bids_identity/02_21_prepare_pair.py) | Verify one BOLD–T1w pair and prepare its isolated BIDS dataset. |
| 🟡 | [02_22_prepare_seeded_pair.py](bids_identity/02_22_prepare_seeded_pair.py) | Require fixed-seed settings when preparing or running an isolated pair. |
| 🟡 | [02_23_verify_continuation.py](bids_identity/02_23_verify_continuation.py) | Verify an existing pair’s inputs and runtime before resuming or reusing its outputs. |
| 🟡 | [02_24_review_continuation.py](bids_identity/02_24_review_continuation.py) | Authorize a documented technical retry for a pair flagged for protocol review. |
