# 02 · Prepare BIDS

Extract the selected DICOMs under `$STUDY/LONI_download/sourcedata/<participant>/<series>/<date>/I<number>/`.

```sh
export BIDS="$STUDY/02-bids/rawdata"
python 02-bids/code/02_00_prepare_bids.py "$STUDY" convert --bids "$BIDS"
python 02-bids/code/02_00_prepare_bids.py "$STUDY" bind --bids "$BIDS"
```

`convert` records each Image ID in `sourcedata/conversion/conversion-audit.tsv`. For an existing BIDS dataset, start with `bind` and supply its conversion evidence. [Binding existing BIDS](02_08_verify_image_pairs.md)

`02-bids/binding/04.epi-execution-manifest.csv` lists ready pairs. The binding receipt identifies their exact images and metadata. [03 · Preprocess](../../03-preprocessing/docs/03_00_preprocess.md)

## Scripts

The standard route uses conversion and binding. Rows 02.05–02.19 document the optional legacy review route.

<a id="script-origins"></a>

<!-- scripts -->
| Order | Code | Task | Input | Output | Source |
|---|---|---|---|---|---|
| 02.00 | [02_00_prepare_bids.py](../code/02_00_prepare_bids.py) | Convert selected series or verify an existing BIDS dataset. | DICOM or existing BIDS | BIDS and binding receipt | Project |
| 02.01 | [02_01_create_dicom_dir_csv.sh](../code/statmind/02_01_create_dicom_dir_csv.sh) | List downloaded DICOM directories. | DICOM directories | Directory inventory | [statMIND adapted](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s3_organize/create_dicom_dir_csv.sh) |
| 02.02 | [02_02_make_subject_list_for_conversions.sh](../code/statmind/02_02_make_subject_list_for_conversions.sh) | Write participant lists for conversion. | Directory inventory | Participant list | [statMIND adapted](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s3_organize/make_subject_list_for_conversions.sh) |
| 02.03 | [02_03_convert_dicom.py](../code/02_03_convert_dicom.py) | Convert selected series with dcm2niix and record hashes. | DICOM and selection receipt | NIfTI, sidecars and conversion audit | Project |
| 02.04 | [02_04_insert_philips_slicetiming.py](../code/statmind/02_04_insert_philips_slicetiming.py) | Add verified Philips slice timing to BOLD sidecars. | Verified timing evidence and sidecars | Updated JSON and change log | [statMIND adapted](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s4b_slice_timing/insert_philips_slicetiming.py) |
| 02.05 | [02_05_build_mastersheet.py](../code/statmind/post_clinica_qc/create_mastersheet/02_05_build_mastersheet.py) | Collect DICOM and NIfTI metadata for legacy review. | DICOM and BIDS folders | Legacy mastersheet | [statMIND adapted](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s5_post_clinica_qc/create_mastersheet/main.py) |
| 02.06 | [02_06_dicom_fields.py](../code/statmind/post_clinica_qc/create_mastersheet/config/02_06_dicom_fields.py) | Define the DICOM tags to extract. | DICOM field definitions | Tag map | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s5_post_clinica_qc/create_mastersheet/config/dicom_fields.py) |
| 02.07 | [02_07_anchors.py](../code/statmind/post_clinica_qc/create_mastersheet/parsers/02_07_anchors.py) | Locate metadata inputs for each session. | Session paths | Metadata locations | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s5_post_clinica_qc/create_mastersheet/parsers/anchors.py) |
| 02.08 | [02_08_path_strategy.py](../code/statmind/post_clinica_qc/create_mastersheet/parsers/path_strategies/02_08_path_strategy.py) | Define the DICOM directory lookup interface. | Directory layout | Path lookup interface | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s5_post_clinica_qc/create_mastersheet/parsers/path_strategies/base.py) |
| 02.09 | [02_09_default_flat.py](../code/statmind/post_clinica_qc/create_mastersheet/parsers/path_strategies/02_09_default_flat.py) | Locate scans in a flat directory. | Flat DICOM root | Series paths | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s5_post_clinica_qc/create_mastersheet/parsers/path_strategies/default_flat.py) |
| 02.10 | [02_10_per_subject.py](../code/statmind/post_clinica_qc/create_mastersheet/parsers/path_strategies/02_10_per_subject.py) | Locate scans in participant directories. | Participant DICOM root | Series paths | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s5_post_clinica_qc/create_mastersheet/parsers/path_strategies/per_subject.py) |
| 02.11 | [02_11_dicom_parser.py](../code/statmind/post_clinica_qc/create_mastersheet/parsers/02_11_dicom_parser.py) | Read DICOM acquisition metadata. | DICOM headers | Acquisition fields | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s5_post_clinica_qc/create_mastersheet/parsers/dicom_parser.py) |
| 02.12 | [02_12_nifti_parser.py](../code/statmind/post_clinica_qc/create_mastersheet/parsers/02_12_nifti_parser.py) | Read NIfTI metadata. | NIfTI and JSON | Image and acquisition fields | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s5_post_clinica_qc/create_mastersheet/parsers/nifti_parser.py) |
| 02.13 | [02_13_structural_probe.py](../code/statmind/post_clinica_qc/create_mastersheet/parsers/02_13_structural_probe.py) | Inspect the structural image directory. | Structural directory | Structural image metadata | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s5_post_clinica_qc/create_mastersheet/parsers/structural_probe.py) |
| 02.14 | [02_14_run_session_heuristics.py](../code/statmind/post_clinica_qc/create_report/02_14_run_session_heuristics.py) | Run session-level quality checks. | Mastersheet and settings | Session QC results | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s5_post_clinica_qc/create_report/run_session_heuristics.py) |
| 02.15 | [02_15_report_config.py](../code/statmind/post_clinica_qc/create_report/scripts/02_15_report_config.py) | Load the session report settings. | Report configuration | Report parameters | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s5_post_clinica_qc/create_report/scripts/config.py) |
| 02.16 | [02_16_heuristics.py](../code/statmind/post_clinica_qc/create_report/scripts/02_16_heuristics.py) | Apply acquisition consistency checks. | Acquisition fields | Heuristic flags | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s5_post_clinica_qc/create_report/scripts/heuristics.py) |
| 02.17 | [02_17_plots.py](../code/statmind/post_clinica_qc/create_report/scripts/02_17_plots.py) | Render session quality plots. | Session QC values | Review plots | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s5_post_clinica_qc/create_report/scripts/plots.py) |
| 02.18 | [02_18_session_pipeline.py](../code/statmind/post_clinica_qc/create_report/scripts/02_18_session_pipeline.py) | Assemble the session quality report. | Checks and plots | Session report | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s5_post_clinica_qc/create_report/scripts/session_pipeline.py) |
| 02.19 | [02_19_validate_handoff.py](../code/02_19_validate_handoff.py) | Validate the legacy conversion handoff. | Conversion and scan evidence | Handoff audit | Project |
| 02.20 | [02_20_bind_images.py](../code/bids_identity/02_20_bind_images.py) | Bind selected IDs to exact BIDS images and hashes. | Selection, BIDS and conversion evidence | Verified pairs and receipt | Project |
| 02.21 | [02_21_prepare_pair.py](../code/bids_identity/02_21_prepare_pair.py) | Verify and isolate one EPI–T1w pair. | Receipt and EPI key | Isolated BIDS pair | Project |
| 02.22 | [02_22_prepare_seeded_pair.py](../code/bids_identity/02_22_prepare_seeded_pair.py) | Apply the fixed-seed processing profile. | Pair and seed profile | Seeded runner configuration | Project |
| 02.23 | [02_23_verify_continuation.py](../code/bids_identity/02_23_verify_continuation.py) | Verify prior outputs before resuming a pair. | Prior attempt records | Verified continuation status | Project |
| 02.24 | [02_24_review_continuation.py](../code/bids_identity/02_24_review_continuation.py) | Apply reviewed retry decisions. | Prior attempts and review | Retry decisions | Project |
<!-- /scripts -->

[All stage guides](./)
