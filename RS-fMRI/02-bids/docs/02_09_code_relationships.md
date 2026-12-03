# 🟥 BIDS preparation code relationships

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project · Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

## 🟩 Conversion and binding

The entry point runs `original` for DICOM conversion, `convert` for BIDS organization and `bind` for pair verification. The inventory and Philips slice-timing tools run separately.

| Script | Role | Output |
|---|---|---|
| <a id="script-02-00"></a>[02_00](../code/02_00_prepare_bids.py) | Convert DICOM series into participant folders, build BIDS and verify BOLD–T1w pairs. | Participant NIfTI/JSON files, BIDS dataset or binding receipt |
| <a id="script-02-01"></a>[02_01](../code/02_01_create_dicom_dir_csv.sh) | List downloaded DICOM directories in a CSV for review. | Directory inventory |
| <a id="script-02-02"></a>[02_02](../code/02_02_make_subject_list_for_conversions.sh) | List participants with extracted DICOMs for Clinica conversion. | Participant list |
| <a id="script-02-03"></a>[02_03](../code/02_03_convert_dicom.py) | Convert selected series with dcm2niix and record image IDs and file hashes. | NIfTI, sidecars and conversion audit |
| <a id="script-02-04"></a>[02_04](../code/02_04_insert_philips_slicetiming.py) | Fill missing Philips BOLD slice timings from matched ADNI acquisition records. | Sidecar audit TSV and updated JSON when applied |
| <a id="script-02-20"></a>[02_20](../code/bids_identity/02_20_bind_images.py) | Match selected image IDs and hashes to BIDS files and write the verification receipt. | Verified pairs and receipt |
| <a id="script-02-25"></a>[02_25](../code/02_25_original_to_bids.py) | Organize selected participant NIfTI/JSON pairs as BIDS. | BIDS dataset and conversion evidence |

[![02_00 dispatches original, convert or bind. Inventory and Philips timing scripts are separate commands.](../../../.github/diagrams/02_00_code_conversion.png)](../../../.github/diagrams/02_00_code_conversion.png)

[Mermaid source](../../../.github/diagrams/02_00_code_conversion.mmd)

## 🟩 Stage 03 pair preparation

Stage 03 calls these helpers to prepare a pair or verify an existing run before continuing.

| Script | Role | Output |
|---|---|---|
| <a id="script-02-21"></a>[02_21](../code/bids_identity/02_21_prepare_pair.py) | Verify one BOLD–T1w pair and prepare its isolated BIDS dataset. | Isolated BIDS pair and runner configuration |
| <a id="script-02-22"></a>[02_22](../code/bids_identity/02_22_prepare_seeded_pair.py) | Require fixed-seed settings when preparing or running an isolated pair. | Seeded pair configuration or requested stage output |
| <a id="script-02-23"></a>[02_23](../code/bids_identity/02_23_verify_continuation.py) | Verify an existing pair’s inputs and runtime before resuming or reusing its outputs. | Verified continuation status |
| <a id="script-02-24"></a>[02_24](../code/bids_identity/02_24_review_continuation.py) | Authorize a documented technical retry for a pair flagged for protocol review. | Verified technical retry receipt |

[![Stage 03 uses fixed-seed pair preparation and continuation checks. Both use the BIDS identity verifier.](../../../.github/diagrams/02_00_code_pair_runtime.png)](../../../.github/diagrams/02_00_code_pair_runtime.png)

[Mermaid source](../../../.github/diagrams/02_00_code_pair_runtime.mmd)

## 🟩 Optional Clinica mastersheet

The mastersheet combines Clinica session records, DICOM tags and NIfTI metadata.

| Script | Role | Output |
|---|---|---|
| <a id="script-02-05"></a>[02_05](../code/post_clinica_qc/create_mastersheet/02_05_build_mastersheet.py) | Combine DICOM, NIfTI and sidecar metadata for optional Clinica conversion review. | Legacy mastersheet |
| <a id="script-02-06"></a>[02_06](../code/post_clinica_qc/create_mastersheet/config/02_06_dicom_fields.py) | Define the DICOM tags used in the Clinica review table. | Tag map |
| <a id="script-02-07"></a>[02_07](../code/post_clinica_qc/create_mastersheet/parsers/02_07_anchors.py) | Keep the latest Clinica conversion record for each participant and visit. | One row per participant and visit, with image paths |
| <a id="script-02-08"></a>[02_08](../code/post_clinica_qc/create_mastersheet/parsers/path_strategies/02_08_path_strategy.py) | Define how to read conversion records and locate their BIDS files. | Path lookup interface |
| <a id="script-02-09"></a>[02_09](../code/post_clinica_qc/create_mastersheet/parsers/path_strategies/02_09_default_flat.py) | Locate BIDS images and sidecars from a shared Clinica conversion directory. | Series paths |
| <a id="script-02-10"></a>[02_10](../code/post_clinica_qc/create_mastersheet/parsers/path_strategies/02_10_per_subject.py) | Locate BIDS images and sidecars from per-participant Clinica conversion directories. | Series paths |
| <a id="script-02-11"></a>[02_11](../code/post_clinica_qc/create_mastersheet/parsers/02_11_dicom_parser.py) | Read acquisition fields from DICOM headers for the review table. | Acquisition fields |
| <a id="script-02-12"></a>[02_12](../code/post_clinica_qc/create_mastersheet/parsers/02_12_nifti_parser.py) | Read NIfTI headers and JSON sidecars for the review table. | Image and acquisition fields |
| <a id="script-02-13"></a>[02_13](../code/post_clinica_qc/create_mastersheet/parsers/02_13_structural_probe.py) | Find structural images and record their dimensions and voxel sizes. | Structural image metadata |

[![The mastersheet command reads Clinica records, DICOMs and structural images and writes the CSV for session review.](../../../.github/diagrams/02_00_code_clinica.png)](../../../.github/diagrams/02_00_code_clinica.png)

[Mastersheet Mermaid source](../../../.github/diagrams/02_00_code_clinica.mmd)

## 🟩 Optional Clinica session review

The review command filters the mastersheet and passes the retained sessions to handoff validation.

| Script | Role | Output |
|---|---|---|
| <a id="script-02-14"></a>[02_14](../code/post_clinica_qc/create_report/02_14_run_session_heuristics.py) | Run Clinica session checks and export retained sessions and missing-file lists. | Session QC results |
| <a id="script-02-15"></a>[02_15](../code/post_clinica_qc/create_report/scripts/02_15_report_config.py) | Map session QC fields to columns in the Clinica review table. | Report parameters |
| <a id="script-02-16"></a>[02_16](../code/post_clinica_qc/create_report/scripts/02_16_heuristics.py) | Define filters for scan duration, acquisition settings and missing files. | Heuristic flags |
| <a id="script-02-17"></a>[02_17](../code/post_clinica_qc/create_report/scripts/02_17_plots.py) | Plot acquisition measures such as repetition time, scan depth and duration. | Review plots |
| <a id="script-02-18"></a>[02_18](../code/post_clinica_qc/create_report/scripts/02_18_session_pipeline.py) | Apply QC filters in phases and summarize which sessions pass each phase. | Session report |
| <a id="script-02-19"></a>[02_19](../code/02_19_validate_handoff.py) | Validate the Clinica session list and export MRIQC input lists. | MRIQC input lists and handoff receipt |

[![Session review calls the QC filters and plots. The retained sessions feed handoff validation.](../../../.github/diagrams/02_00_code_clinica_report.png)](../../../.github/diagrams/02_00_code_clinica_report.png)

[Session review Mermaid source](../../../.github/diagrams/02_00_code_clinica_report.mmd)

[Code index](../code/README.md) · [Run BIDS preparation](../README.md#set-the-bids-path) · [Script inputs and outputs](02_00_prepare_bids.md)
