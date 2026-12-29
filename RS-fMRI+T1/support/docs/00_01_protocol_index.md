# Protocol reference

## Study steps and method IDs

Use [Steps 0–9](../../README.md#steps-and-commands) for a study. The method IDs below refer to the underlying protocol.

For new Step 4B and 5 studies, the automatic CPU budget is the full available allocation. After Step 5, [pack, verify and merge](../../README.md#archive-commands) complete studies to run joint Step 7 imaging QC. Storage-only transfers preserve available files and carry no new processing authorization.

| Study step | Method IDs | Check before continuing |
|---|---|---|
| [1 · Select scans](../../🔴01-selection/README.md) | 3.A, 3.B | Check both acquisition dates in the mapping and resolve uncertain pairs. |
| [2 · Convert DICOM](../../🔴02-dicom-to-nifti/README.md) | 4 | Confirm the selected Image IDs have corresponding NIfTI/JSON files. Skip this step if they already exist. |
| [3 · Build BIDS](../../🔴03-bids/README.md) | 4 | Build sessions from filenames and record the original and BIDS paths. |
| [4A · Prepare inputs](../../🔴04-preprocessing-fMRIPrep/a-preparation/README.md) | 4.B, 5.D | Check evidence for any metadata repairs and review `PREPROCESSING_READY` in the execution manifest. |
| [4B · Preprocess](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/README.md) | 6, 7.B | Use the Step 4A binding and verified JSON. [Optional work cleanup](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_00_preprocess.md#cleanup-work) runs after each session’s published outputs pass verification. Review MRIQC and fMRIPrep reports. |
| [5 · Denoise and compute FC](../../🔴05-postprocessing-XCP-D/README.md) | 8, 10 | [Optional XCP-D work cleanup](../../🔴05-postprocessing-XCP-D/docs/04_00_postprocess.md#cleanup-work) frees space after each session passes verification. Check run status and skipped acquisitions before using derivatives. |
| [6 · Archive and merge](../../🔴06-archive-merge/README.md) | — | Verify complete archive sets and merge batches before pooled review. A single study may skip this stage. |
| [7 · Review the cohort](../../🔴07-quality-control/README.md) | 8, 9.A, 9.B, 10 | Preview cohort flags and JSON–Mayo comparisons. Resolve direction mismatches and visual reviews before inclusion. Retained rows can include pending cases. |
| [8 · Export](../../🔴08-export/README.md) | 12 | Export only imaging-included, clinically eligible runs; check the index and ROI order. |
| [9 · Harmonize FC](../../🔴09-harmonization/README.md) | 14 | Inspect scanner groups and the cross-sectional model design before fitting ComBat. |

The [pairing study](00_19_pairing_study.md) is a separate experiment. Use it to compare candidate windows and evaluate registration and connectivity with alternative T1w references. The [offline example](../reproducibility/00_07_run_examples.md#offline-image-id-pairing-example) demonstrates selection and binding without running preprocessing.

## Repository map

| Folder in this repository | Open it for |
|---|---|
| [Study stages](../../README.md) | Each stage contains its implementation, guide and a numbered entry point. |
| [pipeline/](../pipeline/README.md) | Shared processing utilities |
| [config/](../config) · [workflow/](../workflow) | Configuration templates and managed batch runs |
| [tests/](../tests) · [reproducibility/](../reproducibility/00_07_run_examples.md) | Software checks and practice data |
| [docs/](.) · [provenance/](../provenance) | Setup, research methods and source history |

<a id="steps-and-commands"></a>

## Protocol methods

This reference includes manual portal tasks, optional analyses and historical methods. Run manual commands from `RS-fMRI+T1/` after [setup](../../🔴00-installation/README.md).

| Method ID | Does | Produces | Method guide |
|---|---|---|---|
| 1 | Obtain ADNI access | Approved account | [Manual portal step](../../🔴01-selection/docs/01_01_request_adni_access.md) |
| 2 | Download images and Study Files | DICOM, metadata and clinical CSVs | [Manual portal step](../../🔴02-dicom-to-nifti/docs/02_02_download_images.md) |
| 3 | Inventory downloaded DICOMs | Inventory CSV and subject list | [DICOM inventory](../../🔴02-dicom-to-nifti/docs/02_02_download_images.md#inventory-a-batch) |
| 3.A | Check source QC, NFQ and image identity | image_qc.tsv | [Source QC](../../🔴01-selection/docs/01_02_check_source_quality.md) |
| 3.B | Select unique QC-qualified EPI–T1 pairs using both acquisition dates | Approved pairs, Image ID session mapping, deduplicated download list and held candidates | [Scan selection](../../🔴01-selection/docs/01_03_pair_epi_t1w.md) |
| 4 | Convert DICOM to NIfTI/JSON and copy the pairs into BIDS sessions. | BIDS dataset and path mapping | [Step 2 · Convert DICOM](../../🔴02-dicom-to-nifti/docs/02_00_convert_dicom.md) · [Step 3 · Build BIDS](../../🔴03-bids/docs/02_00_prepare_bids.md) |
| 4.B | Fill verified Philips SliceTiming | Prepared sidecars and repair evidence | [Philips slice timing](../../🔴04-preprocessing-fMRIPrep/a-preparation/docs/02_05_restore_philips_slice_timing.md) |
| 5 · historical | Clinica conversion review retained for reference | Historical mastersheet and conversion heuristics | [Archived Clinica conversion review](../../legacy/clinica/docs/02_06_review_clinica_conversion.md) |
| 5.C | Audit source eligibility and generate session lists | Subject/session CSVs | [Handoff audit](../../🔴04-preprocessing-fMRIPrep/a-preparation/docs/02_07_validate_session_lists.md) |
| 5.D | Verify both selected Image IDs, their individual acquisition dates, file fingerprints and scanner consistency | Binding receipt and pair decisions | [BIDS identity](../../🔴04-preprocessing-fMRIPrep/a-preparation/docs/02_08_verify_image_pairs.md) |
| 6 | Measure image quality | IQM tables and HTML reports | [MRIQC](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_02_measure_image_quality.md) |
| 7 | Preprocess T1w and BOLD | Aligned images, confounds and reports | [Choose the fMRIPrep profile](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_03_choose_fmriprep_profile.md) |
| 7.A | Run the alternative volume/aCompCor profile | Volume derivatives and denoised BOLD | [Volume workflow](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_06_run_volume_profile.md) |
| 7.B | Run sessionwise preprocessing and deliver the pair | Validated `derivatives/fmriprep/`, including volume, surface/CIFTI and FreeSurfer outputs | [Sessionwise preprocessing](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_04_process_sessionwise.md) |
| 7.C | Record ANTs registration progress | Iteration logs and progress.json | [ANTs logging](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_05_log_ants_iterations.md) |
| 7.D | Summarize processing time | attempts.tsv, cases.tsv, summary.json | [Processing times](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_10_summarize_processing_times.md) |
| 8 | Summarize motion and FreeSurfer Euler values | motion_summary.tsv, euler_summary.tsv | [Imaging quality](../../🔴07-quality-control/docs/06_02_review_imaging_quality.md) |
| 8.A | Check retained low-motion duration | paper_motion_summary.tsv and frame masks | [Retained duration](../../🔴07-quality-control/docs/06_01_check_retained_duration.md) |
| 9 | Join imaging and cognitive scores | Merged CSV and clinical HTML plots | [Imaging and clinical scores](../../🔴07-quality-control/docs/06_03_link_clinical_scores.md) |
| 9.A | Check diagnoses against scan dates | clinical_validation.tsv | [Clinical validation](../../🔴07-quality-control/docs/06_04_validate_clinical_matches.md) |
| 9.B | Combine source and clinical eligibility | Eligible, pending, held and excluded records | [Eligibility](../../🔴07-quality-control/docs/06_05_audit_eligibility.md) |
| 10 | Denoise BOLD and review imaging QC | `derivatives/xcp_d/` with denoised BOLD, ROI/FC, ReHo/ALFF and QC | [XCP-D and integrated QC](../../🔴05-postprocessing-XCP-D/docs/04_01_denoise_and_check_results.md) |
| 11 | Extract BOLD means with a selected atlas | timeseries.tsv and ROI coverage | [Atlas extraction](../../🔴05-postprocessing-XCP-D/docs/04_06_extract_regional_timeseries.md) |
| 12 | Export analysis tables, FC matrices and archive summaries | Volume and ROI data frames, labelled FC matrix, manifest and archive metrics | [Analysis export](../../🔴08-export/docs/05_01_load_analysis_outputs.md) |
| 13 | Compare isolated OMP/ITK thread trials against frozen repeat-run tolerances | Actual execution evidence, stage timings, comparison policies and HTML/JSON reports | [Thread reproducibility](00_21_compare_thread_settings.md) |
| 14 | Audit the cross-sectional cohort and fit scanner ComBat on verified XCP-D FC | Original and adjusted edges, design, attrition, estimates and diagnostics | [FC harmonization](../../🔴09-harmonization/docs/07_01_fit_fc_harmonization.md) |

The protocol method IDs above preserve historical numbering and do not name current command files. For current execution, use the [Step 0 installation guide](../../🔴00-installation/README.md), then the numbered stage READMEs. Historical Clinica conversion material remains under [`legacy/clinica`](../../legacy/clinica/).

## Run one resting-state session by hand

Start with [installation and your two paths](../../🔴00-installation/docs/00_02_manual_setup.md#paths-for-a-manual-run). Run each stage from the `RS-fMRI+T1/` directory in the same terminal. The stage pages contain the commands, the settings to change and the files to check before continuing.

### Route A — Verified ADNI pair

[4A · prepare and verify each pair](../../🔴04-preprocessing-fMRIPrep/a-preparation/README.md) → [6 · run MRIQC](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_02_measure_image_quality.md) → [7.B · run fMRIPrep](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_04_process_sessionwise.md) (or [7.C · run it with registration logs](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_05_log_ants_iterations.md)) → [8 · inspect motion and surfaces](../../🔴07-quality-control/docs/06_02_review_imaging_quality.md) → [8.A · check retained time](../../🔴07-quality-control/docs/06_01_check_retained_duration.md) → [7.B · publish the completed pair locally](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_04_process_sessionwise.md#publish-the-completed-pair) → [10 · denoise and verify outputs](../../🔴05-postprocessing-XCP-D/docs/04_01_denoise_and_check_results.md).

Use this route for surface-enabled preprocessing and 36P denoising with global signal regression. See [how method 7.B corrects distortion and builds surfaces](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_04_process_sessionwise.md#what-the-fmriprep-options-do) and [how method 10 models noise, censors frames and computes connectivity](../../🔴05-postprocessing-XCP-D/docs/04_01_denoise_and_check_results.md#what-the-xcp-d-options-do). For new DICOM downloads, begin at [Step 1 · Select scans](../../🔴01-selection/README.md). An existing managed cohort uses its [batch controller](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_09_run_local_batch.md).

### Route B — One-session BIDS dataset

Follow [7.A · volume-only fMRIPrep and aCompCor XCP-D](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_06_run_volume_profile.md) for a BIDS session with T1w and resting BOLD. The preview guides cover [fMRIPrep volume preprocessing](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_06_run_volume_profile.md#what-the-volume-fmriprep-options-do) and [XCP-D aCompCor denoising](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_06_run_volume_profile.md#what-the-volume-xcp-d-options-do).

Use the optional [thread reproducibility experiment](00_21_compare_thread_settings.md)
to measure other OMP/ITK limits in isolated runs before changing production.
Its optional priority launcher uses the next eligible shared slot without waiting
for the whole production queue to finish; the shared five-subject cap remains.


## Configuration

Keep data, private configuration and results outside this repository, for example under `ADNI_DATA/config/` and `ADNI_DATA/results/`.

| Task | Configuration / guide |
|---|---|
| Collection metadata and date-based T1 proposals | [Step 1 code index](../../🔴01-selection/code/README.md) · [policy and evidence](../../🔴01-selection/docs/01_04_pairing_criteria.md) |
| New local batch: preprocessing + XCP-D | [local_batch.seeded.example.json](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/local_batch.seeded.example.json) · [commands](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_09_run_local_batch.md) |
| XCP-D for completed pairs | [xcpd_linc.seeded.example.json](../../🔴05-postprocessing-XCP-D/code/xcpd_linc.seeded.example.json) |
| Alternative volume profile | [config.seeded.example.json](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/code/volume_workflow/config.seeded.example.json) |
| Post-XCP-D FC harmonization | [fc_harmonization.example.json](../../🔴09-harmonization/code/fc_harmonization.example.json) · [methods and sources](../../🔴09-harmonization/docs/07_02_fc_harmonization_evidence.md) |
| Optional thread/tolerance experiment | [thread_reproducibility.example.json](../reproducibility/thread_trials/thread_reproducibility.example.json) |
| Shared paths for optional utilities | [lab_config.example.yaml](../config/lab_config.example.yaml) · [generate YAML](../../🔴00-installation/docs/00_02_manual_setup.md#configuration) |

Check quantitative QC and native HTML reports before final inclusion. Code tests and successful processing alone do not approve research inclusion.

S10 uses `dummy_scans=auto` and the explicit `sessionwise-euler-nss-v1` policy in new seeded configurations. Nonfinite or missing QC evidence remains pending; known failures remain excluded. Euler outliers are evaluated per reconstruction/session with a participant-balanced site reference. Sites with insufficient reference subjects need documented anatomical review. Existing runtimes retain their frozen configuration; revised outputs require a fresh runtime.

## Reference

[Stage evidence and policy](00_09_stage_evidence.md) · [Studies using fMRIPrep and XCP-D](../../🔴05-postprocessing-XCP-D/docs/04_08_preprocessing_postprocessing_evidence.md)

[Seed settings](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_01_fixed_seed_settings.md) · [Host requirements](00_02_platform_execution.md) · [Validation](00_10_validation.md) · [Updates](00_14_update_guide.md)
