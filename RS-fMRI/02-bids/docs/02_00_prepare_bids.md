# 02 · Convert DICOM scans to BIDS

Extract the selected DICOMs under `$ADNI_WORK_DIR/LONI_download/sourcedata/`. Stage 02 searches each batch recursively and matches the participant, scan date and Image ID to the selection. [Download folder examples](02_04_convert_dicom.md#download-folders)

[Run this stage](../README.md)

Use `nifti "$NIFTI_DIR"` to write the selected scans to your chosen folder. Each `<participant>/EPI/` or `<participant>/T1/` subfolder contains NIfTI and JSON files named by acquisition date and Image ID. [Example output](02_04_convert_dicom.md#participant-folders)

Next, `convert "$NIFTI_DIR"` reads that same folder. Both commands default to `$ADNI_WORK_DIR/nifti_from_dicom/` when the path is omitted. The converter uses `metadata/bids_session_mapping.tsv` to write the two images into each Image ID session in `bids/` and records each Image ID in `sourcedata/conversion/conversion-audit.tsv`. For an existing BIDS dataset, start with `bind` and supply its conversion evidence. [Binding existing BIDS](02_08_verify_image_pairs.md)

`02-bids/binding/04.epi-execution-manifest.csv` lists ready pairs. The binding receipt identifies their exact images and metadata. [03 · Preprocess fMRI with fMRIPrep](../../03-preprocessing/README.md)

## Scripts

The standard route runs `nifti`, `convert` and `bind` in order. Rows 02.05–02.19 document the optional legacy review route.

<!-- scripts -->
| Order | Code | Task | Input | Output |
|---|---|---|---|---|
| 02.00 | <a id="script-02-00"></a>[02_00_prepare_bids.py](../code/02_00_prepare_bids.py) | Convert DICOM series into participant folders, build BIDS and verify BOLD–T1w pairs. | Selected DICOM series and selection receipt, or existing BIDS with evidence | Participant folders, BIDS dataset and binding receipt |
| 02.01 | <a id="script-02-01"></a>[02_01_create_dicom_dir_csv.sh](../code/02_01_create_dicom_dir_csv.sh) | List downloaded DICOM directories in a CSV for review. | DICOM directories | Directory inventory |
| 02.02 | <a id="script-02-02"></a>[02_02_make_subject_list_for_conversions.sh](../code/02_02_make_subject_list_for_conversions.sh) | List participants with extracted DICOMs for Clinica conversion. | Directory inventory | Participant list |
| 02.03 | <a id="script-02-03"></a>[02_03_convert_dicom.py](../code/02_03_convert_dicom.py) | Convert selected series with dcm2niix and record image IDs and file hashes. | DICOM and selection receipt | NIfTI, sidecars and conversion audit |
| 02.04 | <a id="script-02-04"></a>[02_04_insert_philips_slicetiming.py](../code/02_04_insert_philips_slicetiming.py) | Fill missing Philips BOLD slice timings from matched ADNI acquisition records. | Verified timing evidence and sidecars | Updated JSON and change log |
| 02.05 | <a id="script-02-05"></a>[02_05_build_mastersheet.py](../code/post_clinica_qc/create_mastersheet/02_05_build_mastersheet.py) | Combine DICOM, NIfTI and sidecar metadata for optional Clinica conversion review. | DICOM and BIDS folders | Legacy mastersheet |
| 02.06 | <a id="script-02-06"></a>[02_06_dicom_fields.py](../code/post_clinica_qc/create_mastersheet/config/02_06_dicom_fields.py) | Define the DICOM tags used in the Clinica review table. | DICOM field definitions | Tag map |
| 02.07 | <a id="script-02-07"></a>[02_07_anchors.py](../code/post_clinica_qc/create_mastersheet/parsers/02_07_anchors.py) | Keep the latest Clinica conversion record for each participant and visit. | Session paths | Metadata locations |
| 02.08 | <a id="script-02-08"></a>[02_08_path_strategy.py](../code/post_clinica_qc/create_mastersheet/parsers/path_strategies/02_08_path_strategy.py) | Define how to read conversion records and locate their BIDS files. | Directory layout | Path lookup interface |
| 02.09 | <a id="script-02-09"></a>[02_09_default_flat.py](../code/post_clinica_qc/create_mastersheet/parsers/path_strategies/02_09_default_flat.py) | Locate BIDS images and sidecars from a shared Clinica conversion directory. | Flat DICOM root | Series paths |
| 02.10 | <a id="script-02-10"></a>[02_10_per_subject.py](../code/post_clinica_qc/create_mastersheet/parsers/path_strategies/02_10_per_subject.py) | Locate BIDS images and sidecars from per-participant Clinica conversion directories. | Participant DICOM root | Series paths |
| 02.11 | <a id="script-02-11"></a>[02_11_dicom_parser.py](../code/post_clinica_qc/create_mastersheet/parsers/02_11_dicom_parser.py) | Read acquisition fields from DICOM headers for the review table. | DICOM headers | Acquisition fields |
| 02.12 | <a id="script-02-12"></a>[02_12_nifti_parser.py](../code/post_clinica_qc/create_mastersheet/parsers/02_12_nifti_parser.py) | Read NIfTI headers and JSON sidecars for the review table. | NIfTI and JSON | Image and acquisition fields |
| 02.13 | <a id="script-02-13"></a>[02_13_structural_probe.py](../code/post_clinica_qc/create_mastersheet/parsers/02_13_structural_probe.py) | Find structural images and record their dimensions and voxel sizes. | Structural directory | Structural image metadata |
| 02.14 | <a id="script-02-14"></a>[02_14_run_session_heuristics.py](../code/post_clinica_qc/create_report/02_14_run_session_heuristics.py) | Run Clinica session checks and export retained sessions and missing-file lists. | Mastersheet and settings | Session QC results |
| 02.15 | <a id="script-02-15"></a>[02_15_report_config.py](../code/post_clinica_qc/create_report/scripts/02_15_report_config.py) | Map session QC fields to columns in the Clinica review table. | Report configuration | Report parameters |
| 02.16 | <a id="script-02-16"></a>[02_16_heuristics.py](../code/post_clinica_qc/create_report/scripts/02_16_heuristics.py) | Define filters for scan duration, acquisition settings and missing files. | Acquisition fields | Heuristic flags |
| 02.17 | <a id="script-02-17"></a>[02_17_plots.py](../code/post_clinica_qc/create_report/scripts/02_17_plots.py) | Plot acquisition measures such as repetition time, scan depth and duration. | Session QC values | Review plots |
| 02.18 | <a id="script-02-18"></a>[02_18_session_pipeline.py](../code/post_clinica_qc/create_report/scripts/02_18_session_pipeline.py) | Apply QC filters in phases and summarize which sessions pass each phase. | Checks and plots | Session report |
| 02.19 | <a id="script-02-19"></a>[02_19_validate_handoff.py](../code/02_19_validate_handoff.py) | Validate the Clinica session list and export MRIQC input lists. | Conversion and scan evidence | Handoff audit |
| 02.20 | <a id="script-02-20"></a>[02_20_bind_images.py](../code/bids_identity/02_20_bind_images.py) | Verify historical bindings with the released validator. | Selection, BIDS and conversion evidence | Verified pairs and receipt |
| 02.21 | <a id="script-02-21"></a>[02_21_prepare_pair.py](../code/bids_identity/02_21_prepare_pair.py) | Verify one BOLD–T1w pair and prepare its isolated BIDS dataset. | Receipt and EPI key | Isolated BIDS pair |
| 02.22 | <a id="script-02-22"></a>[02_22_prepare_seeded_pair.py](../code/bids_identity/02_22_prepare_seeded_pair.py) | Require fixed-seed settings when preparing or running an isolated pair. | Pair and seed profile | Seeded runner configuration |
| 02.23 | <a id="script-02-23"></a>[02_23_verify_continuation.py](../code/bids_identity/02_23_verify_continuation.py) | Verify an existing pair’s inputs and runtime before resuming or reusing its outputs. | Prior attempt records | Verified continuation status |
| 02.24 | <a id="script-02-24"></a>[02_24_review_continuation.py](../code/bids_identity/02_24_review_continuation.py) | Authorize a documented technical retry for a pair flagged for protocol review. | Prior attempts and review | Retry decisions |
| 02.25 | <a id="script-02-25"></a>[02_25_original_to_bids.py](../code/02_25_original_to_bids.py) | Organize selected participant NIfTI/JSON pairs as BIDS. | Participant NIfTI/JSON pairs and an optional selection receipt | BIDS dataset and conversion records |
| 02.26 | <a id="script-02-26"></a>[02_26_bind_pairs.py](../code/bids_identity/02_26_bind_pairs.py) | Check each mapped pair against its two acquisition dates and exact BIDS files. | Selection receipt, mapping, BIDS and conversion evidence | Verified pair plans and binding receipt |
<!-- /scripts -->

## 🟩 Code relationships

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project · Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

### 🟨 Conversion and binding

The entry point runs `nifti` for DICOM conversion, `convert` for BIDS organization and `bind` for pair verification. The inventory and Philips slice-timing tools run separately.

[![02_00 dispatches nifti, convert or bind. Convert accepts participant NIfTI folders or a DICOM download and can apply reviewed Philips slice timing.](../../../.github/diagrams/02_00_code_conversion.png)](../../../.github/diagrams/02_00_code_conversion.png)

[Mermaid source](../../../.github/diagrams/02_00_code_conversion.mmd)

<a id="stage-03-pair-preparation"></a>

### 🟨 Stage 03 pair preparation

Stage 03 calls these helpers to prepare a pair or verify an existing run before continuing.

[![Stage 03 uses fixed-seed pair preparation and continuation checks. Both use the BIDS identity verifier.](../../../.github/diagrams/02_00_code_pair_runtime.png)](../../../.github/diagrams/02_00_code_pair_runtime.png)

[Mermaid source](../../../.github/diagrams/02_00_code_pair_runtime.mmd)

### 🟨 Optional Clinica mastersheet

The mastersheet combines Clinica session records, DICOM tags and NIfTI metadata.

[![The mastersheet command reads Clinica records, DICOMs and structural images and writes the CSV for session review.](../../../.github/diagrams/02_00_code_clinica.png)](../../../.github/diagrams/02_00_code_clinica.png)

[Mastersheet Mermaid source](../../../.github/diagrams/02_00_code_clinica.mmd)

### 🟨 Optional Clinica session review

The review command filters the mastersheet and passes the retained sessions to handoff validation.

[![Session review calls the QC filters and plots. The retained sessions feed handoff validation.](../../../.github/diagrams/02_00_code_clinica_report.png)](../../../.github/diagrams/02_00_code_clinica_report.png)

[Session review Mermaid source](../../../.github/diagrams/02_00_code_clinica_report.mmd)

[All stage guides](./)
