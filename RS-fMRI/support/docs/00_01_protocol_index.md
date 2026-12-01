# Protocol reference

| Folder in this repository | Open it for |
|---|---|
| [Study stages](../../README.md) | Each stage contains its implementation, guide and a numbered entry point. |
| [pipeline/](../pipeline/README.md) | Shared utilities and compatibility paths for earlier commands |
| [config/](../config) · [workflow/](../workflow) | Configuration templates and managed batch runs |
| [tests/](../tests) · [reproducibility/](../reproducibility/00_07_run_examples.md) | Software checks and practice data |
| [docs/](.) · [provenance/](../provenance) | Setup, research methods and source history |

<a id="steps-and-commands"></a>

## Protocol methods

These IDs identify methods in the integrated protocol. Use the [seven study stages](../../README.md) for execution order. Run commands from `RS-fMRI/` after [setup](00_03_installation.md).

| Step | Does | Produces | Method guide |
|---|---|---|---|
| 1 | Obtain ADNI access | Approved account | [Manual portal step](../../01-selection/01_01_request_adni_access.md) |
| 2 | Download images and Study Files | DICOM, metadata and clinical CSVs | [Manual portal step](../../02-bids/02_02_download_images.md) |
| 3 | Inventory downloaded DICOMs | Inventory CSV and subject list | [DICOM inventory](../../02-bids/02_03_inventory_dicom.md) |
| 3.A | Check source QC, NFQ and image identity | image_qc.tsv | [Source QC](../../01-selection/source_qc/01_02_check_source_quality.md) |
| 3.B | Preserve collection images and propose T1 references by actual scan date | Row-level phase/scanner inventory, strict download list, pairing manifest and optional historical ID comparison | [Scan selection](../../01-selection/image_selection/01_03_pair_epi_t1w.md) |
| 4 | Convert DICOM to BIDS | NIfTI, JSON and conversion records | [Convert each Image ID with dcm2niix](../../02-bids/02_04_convert_dicom.md) |
| 4.B | Fill verified Philips SliceTiming | Updated sidecars and audit TSV | [Philips slice timing](../../02-bids/02_05_restore_philips_slice_timing.md) |
| 5 | Optional historical mastersheet and scan-parameter checks | Mastersheet and final_heuristics.tsv | [Mastersheet and session heuristics](../../02-bids/post_clinica_qc/02_06_review_clinica_conversion.md) |
| 5.C | Audit source eligibility and generate session lists | Subject/session CSVs | [Handoff audit](../../02-bids/02_07_validate_session_lists.md) |
| 5.D | Verify a same-day EPI–T1 pair and scanner consistency | Binding receipt and prepared runtime | [BIDS identity](../../02-bids/bids_identity/02_08_verify_image_pairs.md) |
| 6 | Measure image quality | IQM tables and HTML reports | [MRIQC](../../03-preprocessing/03_02_measure_image_quality.md) |
| 7 | Preprocess T1w and BOLD | Aligned images, confounds and reports | [Choose the fMRIPrep profile](../../03-preprocessing/03_03_choose_fmriprep_profile.md) |
| 7.A | Run the alternative volume/aCompCor profile | Volume derivatives and denoised BOLD | [Volume workflow](../../03-preprocessing/volume_workflow/03_06_run_volume_profile.md) |
| 7.B | Run sessionwise preprocessing and deliver the pair | Volume, surface/CIFTI and FreeSurfer outputs | [Sessionwise preprocessing](../../03-preprocessing/sessionwise_preprocessing/03_04_process_sessionwise.md) |
| 7.C | Record ANTs registration progress | Iteration logs and progress.json | [ANTs logging](../../03-preprocessing/03_05_log_ants_iterations.md) |
| 7.D | Summarize processing time | attempts.tsv, cases.tsv, summary.json | [Processing times](../../03-preprocessing/03_10_summarize_processing_times.md) |
| 8 | Summarize motion and FreeSurfer Euler values | motion_summary.tsv, euler_summary.tsv | [Imaging quality](../../06-quality-control/06_02_review_imaging_quality.md) |
| 8.A | Check retained low-motion duration | paper_motion_summary.tsv and frame masks | [Retained duration](../../06-quality-control/06_01_check_retained_duration.md) |
| 9 | Join imaging and cognitive scores | Merged CSV and clinical HTML plots | [Imaging and clinical scores](../../06-quality-control/06_03_link_clinical_scores.md) |
| 9.A | Check diagnoses against scan dates | clinical_validation.tsv | [Clinical validation](../../06-quality-control/06_04_validate_clinical_matches.md) |
| 9.B | Combine source and clinical eligibility | Retained, held and excluded tables | [Eligibility](../../06-quality-control/06_05_audit_eligibility.md) |
| 10 | Denoise BOLD and review imaging QC | Denoised BOLD, ROI/FC, ReHo/ALFF and QC | [XCP-D and integrated QC](../../04-postprocessing/xcpd_integrated_qc/04_01_denoise_and_check_results.md) |
| 11 | Extract BOLD means with a selected atlas | timeseries.tsv and ROI coverage | [Atlas extraction](../../04-postprocessing/atlas_bold/04_06_extract_regional_timeseries.md) |
| 12 | Export analysis tables, FC matrices and archive summaries | Volume and ROI data frames, labelled FC matrix, manifest and archive metrics | [Analysis export](../../05-export/05_01_load_analysis_outputs.md) |
| 13 | Compare isolated OMP/ITK thread trials against frozen repeat-run tolerances | Actual execution evidence, stage timings, comparison policies and HTML/JSON reports | [Thread reproducibility](../../04-postprocessing/reproducibility/04_07_compare_thread_settings.md) |
| 14 | Audit the cross-sectional cohort and fit scanner ComBat on verified XCP-D FC | Original and adjusted edges, design, attrition, estimates and diagnostics | [FC harmonization](../../07-harmonization/fc_harmonization/07_01_fit_fc_harmonization.md) |

## Run one resting-state session by hand

Start with [installation and your two paths](00_03_installation.md#paths-for-a-manual-run). Run each stage from the `RS-fMRI/` directory in the same terminal. The stage pages contain the commands, the settings to change and the files to check before continuing.

### Route A — Verified ADNI pair

[5.D · match the EPI and T1w and check intake](../../02-bids/bids_identity/02_08_verify_image_pairs.md) → [6 · run MRIQC](../../03-preprocessing/03_02_measure_image_quality.md) → [7.B · run fMRIPrep](../../03-preprocessing/sessionwise_preprocessing/03_04_process_sessionwise.md) (or [7.C · run it with registration logs](../../03-preprocessing/03_05_log_ants_iterations.md)) → [8 · inspect motion and surfaces](../../06-quality-control/06_02_review_imaging_quality.md) → [8.A · check retained time](../../06-quality-control/06_01_check_retained_duration.md) → [7.B · publish the completed pair locally](../../03-preprocessing/sessionwise_preprocessing/03_04_process_sessionwise.md#publish-the-completed-pair) → [10 · denoise and verify outputs](../../04-postprocessing/xcpd_integrated_qc/04_01_denoise_and_check_results.md).

Use this route for surface-enabled preprocessing and 36P denoising with global signal regression. To read a command, see [how 7.B corrects distortion and builds surfaces](../../03-preprocessing/sessionwise_preprocessing/03_04_process_sessionwise.md#what-the-fmriprep-options-do) and [how Step 10 models noise, censors frames and computes connectivity](../../04-postprocessing/xcpd_integrated_qc/04_01_denoise_and_check_results.md#what-the-xcp-d-options-do). For DICOM downloads, begin at [Steps 1–5](#steps-and-commands). An existing managed cohort uses its [batch controller](../../03-preprocessing/03_09_run_local_batch.md).

### Route B — One-session BIDS dataset

Follow [7.A · volume-only fMRIPrep and aCompCor XCP-D](../../03-preprocessing/volume_workflow/03_06_run_volume_profile.md) for a BIDS session with T1w and resting BOLD. The preview guides cover [fMRIPrep volume preprocessing](../../03-preprocessing/volume_workflow/03_06_run_volume_profile.md#what-the-volume-fmriprep-options-do) and [XCP-D aCompCor denoising](../../03-preprocessing/volume_workflow/03_06_run_volume_profile.md#what-the-volume-xcp-d-options-do).

Use the optional [thread reproducibility experiment](../../04-postprocessing/reproducibility/04_07_compare_thread_settings.md)
to measure other OMP/ITK limits in isolated runs before changing production.
Its optional priority launcher uses the next eligible shared slot without waiting
for the whole production queue to finish; the shared five-subject cap remains.


## Configuration

Keep data, private configuration and results outside this repository, for example under `ADNI_DATA/config/` and `ADNI_DATA/results/`.

| Task | Configuration / guide |
|---|---|
| Collection metadata and date-based T1 proposals | [image_selection.example.json](../../01-selection/image_selection.example.json) · [policy and evidence](../../01-selection/01_04_pairing_criteria.md) |
| New local batch: preprocessing + XCP-D | [local_batch.seeded.example.json](../../03-preprocessing/local_batch.seeded.example.json) · [commands](../../03-preprocessing/03_09_run_local_batch.md) |
| XCP-D for completed pairs | [xcpd_linc.seeded.example.json](../../04-postprocessing/xcpd_linc.seeded.example.json) |
| Alternative volume profile | [config.seeded.example.json](../../03-preprocessing/volume_workflow/config.seeded.example.json) |
| Post-XCP-D FC harmonization | [fc_harmonization.example.json](../../07-harmonization/fc_harmonization.example.json) · [methods and sources](../../07-harmonization/07_02_fc_harmonization_evidence.md) |
| Optional thread/tolerance experiment | [thread_reproducibility.example.json](../../04-postprocessing/thread_reproducibility.example.json) |
| Shared paths for optional utilities | [lab_config.example.yaml](../config/lab_config.example.yaml) · [generate YAML](00_03_installation.md#configuration) |

Check quantitative QC and native HTML reports before final inclusion. Code tests and successful processing alone do not approve research inclusion.

S10 uses `dummy_scans=auto` and the explicit `sessionwise-euler-nss-v1` policy in new seeded configurations. Nonfinite or missing QC evidence remains pending; known failures remain excluded. Euler outliers are evaluated per reconstruction/session with a participant-balanced site reference. Sites with insufficient reference subjects need documented anatomical review. Existing runtimes retain their frozen configuration; revised outputs require a fresh runtime.

## Reference

[Stage evidence and policy](00_09_stage_evidence.md) · [Studies using fMRIPrep and XCP-D](../../04-postprocessing/04_08_preprocessing_postprocessing_evidence.md)

[Seed settings](../../03-preprocessing/03_01_fixed_seed_settings.md) · [Host requirements](00_02_platform_execution.md) · [Validation](00_10_validation.md) · [Updates](00_14_update_guide.md)

Adapted and modified from [statMINDlab/ADNI_fMRI_protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3). Original [GPL license](../pipeline/LICENSE), [CITATION.cff](../pipeline/CITATION.cff) and [attribution](../NOTICE.md) are retained.
