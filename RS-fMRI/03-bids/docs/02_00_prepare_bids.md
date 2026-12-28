# Step 3 · Build BIDS and verify BOLD–T1w pairs

[Run Step 3](../README.md#run) · [All Step 3 guides](README.md)

Step 3 groups the selected images into BIDS sessions with `convert`. After reviewing the conversion audit, run `bind` to identify the pairs ready for preprocessing.

Both commands check the local module links at startup. After an update, rerun the usual command to restore missing links such as `dcm2niix/phase_encoding.py`. If a local file occupies a required path, the command stops and reports the path. Move the conflicting file to a safe location before retrying.

<a id="step-2--convert-dicom-scans-to-nifti"></a>

## Choose the starting point

| Available data | How to proceed |
|---|---|
| [Step 2 output](../../02-dicom-to-nifti/docs/02_00_convert_dicom.md#continue-to-step-3) | Run `convert "$NIFTI_DIR"` with the same folder used in Step 2. The default is `$ADNI_WORK_DIR/nifti_from_dicom/`. |
| Existing ADNI BIDS dataset | Go to [pair verification](#verify-the-pairs). Supply the reviewed selection and conversion evidence. |

<a id="step-3--convert-nifti-to-bids"></a>

## Build the BIDS sessions

The [conversion command](../README.md#nifti-to-bids) reads the participant folders and conversion records from `NIFTI_DIR`. It uses the Step 1 receipt and its `metadata/bids_session_mapping.tsv` to pair the images. The default destination is a new `$ADNI_WORK_DIR/bids/` folder. If it already exists, [choose a fresh destination](#choose-a-revised-bids-destination).

Each approved pair gets one [BIDS session](../README.md#results) labelled with both Image IDs. Repeated EPI acquisitions on the same day get separate sessions. A shared T1w appears in each mapped session. Review `bids/sourcedata/conversion/conversion-audit.tsv` and the recorded hashes before binding. For missing Philips slice timing, see the [Philips recovery guide](02_05_restore_philips_slice_timing.md).

### Restore a missing phase-encoding direction

By default, `convert` leaves the BOLD JSON direction unchanged even when Step 1 registered a Mayo table. `bind` requires `PhaseEncodingDirection` to be `i`, `i-`, `j`, `j-`, `k` or `k-`. It skips unresolved pairs, records the reason in `metadata/pipeline_errors.xlsx` and passes the verified pairs to Step 4.

For optional recovery, append `--mayo-qc "$ADNI_WORK_DIR/LONI_download/clindata/MAYO_GO2.csv"` to the [conversion command](../README.md#run). Use the actual GO/2 QC path recorded by Step 1. This applies to a new conversion from NIfTI or DICOM. Existing directions are preserved.

Recovery uses the Step 1 Mayo GO/2 QC and MRIQC tables. It requires agreement on the Image ID, participant, acquisition date and LONI series, and matches the BOLD sidecar's DICOM Series Instance UID through MRIQC. Only a unique AP or PA value is mapped to the voxel axis of that NIfTI. Blank, `Indeterminate`, `NoEval` and conflicting evidence leave the direction unresolved. [Step 7](../../07-quality-control/docs/06_00_review_cohort.md#phase-encoding-review) reports restored values separately.

An archived numeric UID with zero-padded components is kept verbatim when it exactly matches the Stage 1 series UID.

The private `sourcedata/conversion/conversion.json` records the source table fingerprints, matched rows, derived direction and original and repaired sidecar hashes. Binding replays the repair. To apply this to an already converted dataset, build a fresh BIDS destination. [Mayo QC field specification](https://adni.bitbucket.io/reference/docs/MAYOADIRL_MRI_IMAGEQC/ADNI_data_file_specifications_quality.pdf#page=3) · [BIDS direction convention](https://bids-specification.readthedocs.io/en/stable/modality-specific-files/magnetic-resonance-imaging-data.html#in-plane-spatial-encoding)

## Verify the pairs

Run [`bind`](../README.md#verify-the-boldt1w-pairs) on the reviewed dataset. It compares the images, headers, acquisition identities and recorded hashes with the selection. For an external dataset, supply `--bids PATH` and [independent conversion evidence](02_08_verify_image_pairs.md).

| Default output under `$ADNI_WORK_DIR/` | What to check |
|---|---|
| `02-bids/binding/04.epi-execution-manifest.csv` | Only pairs marked `PREPROCESSING_READY` can proceed. Review `READINESS_BLOCKERS` for other pairs. |
| `metadata/pipeline_errors.xlsx` | Look up held or skipped pairs by Image ID. If no pair qualifies, `bind` reports an error. |
| `02-bids/binding/07.binding-receipt.json` | Keep the receipt with its matching BIDS dataset for [Step 4 · Preprocessing](../../04-preprocessing/README.md). |

## Choose a revised BIDS destination

From `RS-fMRI/`, keep `NIFTI_DIR` set to the Step 2 output and choose fresh paths for BIDS and its binding. Review the conversion audit before running `bind`.

```sh
NIFTI_DIR="${NIFTI_DIR:-$ADNI_WORK_DIR/nifti_from_dicom}"
BIDS="$ADNI_WORK_DIR/02-bids/revised-rawdata"
.venv/bin/python 03-bids/code/02_00_prepare_bids.py "$ADNI_WORK_DIR" convert "$NIFTI_DIR" --bids "$BIDS"
```

Review `$BIDS/sourcedata/conversion/conversion-audit.tsv` first. Then verify the pairs in the same terminal.

```sh
.venv/bin/python 03-bids/code/02_00_prepare_bids.py "$ADNI_WORK_DIR" bind --bids "$BIDS" --binding-dir "$ADNI_WORK_DIR/02-bids/revised-binding"
```

In [Step 4](../../04-preprocessing/README.md#revised-binding), keep `--bids "$BIDS"` and pass `--binding "$ADNI_WORK_DIR/02-bids/revised-binding/07.binding-receipt.json"`. An existing preprocessing cohort retains its original receipt.

## Other conversion options

- To build BIDS directly from DICOM, use `convert --dicom "/path/to/extracted/DICOMs"` without a NIfTI folder argument. To retain separate participant NIfTI folders, start with [Step 2](../../02-dicom-to-nifti/docs/02_00_convert_dicom.md).
- For historical imports without an Image ID mapping, `convert --legacy-date-sessions` permits date-based sessions. To bind a standalone import, supply the reviewed selection and independent `--evidence` outside the BIDS directory.

## Scripts

The table lists the scripts in this folder, including the shared conversion tools. For the standard Step 3 workflow, follow 02.00, 02.25 and 02.26. Rows 02.05–02.19 cover optional historical Clinica review.

<!-- scripts -->
| Order | Code | Task | Input | Output |
|---|---|---|---|---|
| 02.00 | <a id="script-02-00"></a>[02_00_prepare_bids.py](../code/02_00_prepare_bids.py) | Convert DICOM series into participant folders, build BIDS and verify BOLD–T1w pairs. | Participant NIfTI/JSON or DICOM series with a selection receipt, or existing BIDS with evidence | Participant folders, BIDS dataset and binding receipt |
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
| 02.27 | <a id="script-02-27"></a>[02_27_restore_phase_encoding.py](../code/02_27_restore_phase_encoding.py) | Compare BOLD directions in Step 7 and optionally restore missing values in Step 3. | BOLD JSON, Mayo QC and MRIQC rows, NIfTI orientation | Comparison status or repaired sidecar with evidence |
<!-- /scripts -->

## 🟩 Code relationships

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project · Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

### 🟨 Conversion and binding

Follow the `convert` branch from the participant folders to `bids/`, then the `bind` branch to the Step 4 receipt. The shared diagram also shows the [Step 2](../../02-dicom-to-nifti/docs/02_00_convert_dicom.md) input path. Mayo recovery requires `--mayo-qc`.

[![02_00 dispatches nifti, convert or bind. Convert can restore missing phase encoding on request and apply reviewed Philips slice timing.](../../../.github/diagrams/02_00_code_conversion.png)](../../../.github/diagrams/02_00_code_conversion.png)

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
