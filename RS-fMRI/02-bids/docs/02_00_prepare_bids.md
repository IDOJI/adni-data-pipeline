# 02 · Convert DICOM scans to BIDS

Extract the selected DICOMs under `$ADNI_WORK_DIR/LONI_download/sourcedata/`. Stage 02 searches each batch recursively and matches the participant, scan date and Image ID to the selection. [Download folder examples](02_04_convert_dicom.md#download-folders)

[Run this stage](../README.md)

Use `original` to create participant-organized NIfTI and JSON files directly from the selected DICOMs. Check each scan under `Original/<participant>/EPI/` or `Original/<participant>/T1/` by its acquisition date and Image ID. [Example output](02_04_convert_dicom.md#participant-folders)

Next, `convert` reads `$ADNI_WORK_DIR/Original/`, writes the BIDS dataset and records each Image ID in `sourcedata/conversion/conversion-audit.tsv`. For an existing BIDS dataset, start with `bind` and supply its conversion evidence. [Binding existing BIDS](02_08_verify_image_pairs.md)

`02-bids/binding/04.epi-execution-manifest.csv` lists ready pairs. The binding receipt identifies their exact images and metadata. [03 · Preprocess fMRI with fMRIPrep](../../03-preprocessing/README.md)

## Scripts

The standard route runs `original`, `convert` and `bind` in order. Rows 02.05–02.19 document the optional legacy review route.

<!-- scripts -->
| Order | Code | Task | Input | Output |
|---|---|---|---|---|
| 02.00 | [02_00_prepare_bids.py](../code/02_00_prepare_bids.py) | Convert DICOMs to participant NIfTI/JSON pairs, organize the pairs as BIDS and verify them. | Selected DICOM series and selection receipt, or existing BIDS with evidence | Participant folders, BIDS dataset and binding receipt |
| 02.01 | [02_01_create_dicom_dir_csv.sh](../code/02_01_create_dicom_dir_csv.sh) | List downloaded DICOM directories. | DICOM directories | Directory inventory |
| 02.02 | [02_02_make_subject_list_for_conversions.sh](../code/02_02_make_subject_list_for_conversions.sh) | Write participant lists for conversion. | Directory inventory | Participant list |
| 02.03 | [02_03_convert_dicom.py](../code/02_03_convert_dicom.py) | Convert selected series with dcm2niix and record hashes. | DICOM and selection receipt | NIfTI, sidecars and conversion audit |
| 02.04 | [02_04_insert_philips_slicetiming.py](../code/02_04_insert_philips_slicetiming.py) | Add verified Philips slice timing to BOLD sidecars. | Verified timing evidence and sidecars | Updated JSON and change log |
| 02.05 | [02_05_build_mastersheet.py](../code/post_clinica_qc/create_mastersheet/02_05_build_mastersheet.py) | Collect DICOM and NIfTI metadata for legacy review. | DICOM and BIDS folders | Legacy mastersheet |
| 02.06 | [02_06_dicom_fields.py](../code/post_clinica_qc/create_mastersheet/config/02_06_dicom_fields.py) | Define the DICOM tags to extract. | DICOM field definitions | Tag map |
| 02.07 | [02_07_anchors.py](../code/post_clinica_qc/create_mastersheet/parsers/02_07_anchors.py) | Locate metadata inputs for each session. | Session paths | Metadata locations |
| 02.08 | [02_08_path_strategy.py](../code/post_clinica_qc/create_mastersheet/parsers/path_strategies/02_08_path_strategy.py) | Define the DICOM directory lookup interface. | Directory layout | Path lookup interface |
| 02.09 | [02_09_default_flat.py](../code/post_clinica_qc/create_mastersheet/parsers/path_strategies/02_09_default_flat.py) | Locate scans in a flat directory. | Flat DICOM root | Series paths |
| 02.10 | [02_10_per_subject.py](../code/post_clinica_qc/create_mastersheet/parsers/path_strategies/02_10_per_subject.py) | Locate scans in participant directories. | Participant DICOM root | Series paths |
| 02.11 | [02_11_dicom_parser.py](../code/post_clinica_qc/create_mastersheet/parsers/02_11_dicom_parser.py) | Read DICOM acquisition metadata. | DICOM headers | Acquisition fields |
| 02.12 | [02_12_nifti_parser.py](../code/post_clinica_qc/create_mastersheet/parsers/02_12_nifti_parser.py) | Read NIfTI metadata. | NIfTI and JSON | Image and acquisition fields |
| 02.13 | [02_13_structural_probe.py](../code/post_clinica_qc/create_mastersheet/parsers/02_13_structural_probe.py) | Inspect the structural image directory. | Structural directory | Structural image metadata |
| 02.14 | [02_14_run_session_heuristics.py](../code/post_clinica_qc/create_report/02_14_run_session_heuristics.py) | Run session-level quality checks. | Mastersheet and settings | Session QC results |
| 02.15 | [02_15_report_config.py](../code/post_clinica_qc/create_report/scripts/02_15_report_config.py) | Load the session report settings. | Report configuration | Report parameters |
| 02.16 | [02_16_heuristics.py](../code/post_clinica_qc/create_report/scripts/02_16_heuristics.py) | Apply acquisition consistency checks. | Acquisition fields | Heuristic flags |
| 02.17 | [02_17_plots.py](../code/post_clinica_qc/create_report/scripts/02_17_plots.py) | Render session quality plots. | Session QC values | Review plots |
| 02.18 | [02_18_session_pipeline.py](../code/post_clinica_qc/create_report/scripts/02_18_session_pipeline.py) | Assemble the session quality report. | Checks and plots | Session report |
| 02.19 | [02_19_validate_handoff.py](../code/02_19_validate_handoff.py) | Validate the legacy conversion handoff. | Conversion and scan evidence | Handoff audit |
| 02.20 | [02_20_bind_images.py](../code/bids_identity/02_20_bind_images.py) | Bind selected IDs to exact BIDS images and hashes. | Selection, BIDS and conversion evidence | Verified pairs and receipt |
| 02.21 | [02_21_prepare_pair.py](../code/bids_identity/02_21_prepare_pair.py) | Verify and isolate one EPI–T1w pair. | Receipt and EPI key | Isolated BIDS pair |
| 02.22 | [02_22_prepare_seeded_pair.py](../code/bids_identity/02_22_prepare_seeded_pair.py) | Apply the fixed-seed processing profile. | Pair and seed profile | Seeded runner configuration |
| 02.23 | [02_23_verify_continuation.py](../code/bids_identity/02_23_verify_continuation.py) | Verify prior outputs before resuming a pair. | Prior attempt records | Verified continuation status |
| 02.24 | [02_24_review_continuation.py](../code/bids_identity/02_24_review_continuation.py) | Apply reviewed retry decisions. | Prior attempts and review | Retry decisions |
| 02.25 | [02_25_original_to_bids.py](../code/02_25_original_to_bids.py) | Organize selected EPI/T1 files as BIDS. | Participant NIfTI/JSON pairs and an optional selection receipt | BIDS dataset and conversion records |
<!-- /scripts -->

[All stage guides](./)
