# XCP-D outputs and quality checks

Use the [study command](../README.md#run) with verified Step 4B derivatives. For separately published pairs, use the [manual route](04_02_xcpd_execution_routes.md).

## Verify

1. Open `Step05_postprocessing-XCP-D/processed-pairs.json` for the configuration ID and pair paths. Review each pair’s `qc_report.html` and `s10/<config-id>/archive_ready.json`. The receipt records one status per run.
2. For `success`, follow `xcpd_attempt` to the recorded attempt under `s10/<config-id>/runs/<run>/attempt-*/`. Check `status: success`, `exit_code: 0` and `input_unchanged: true` in `execution.json`. In `output_validation.json`, check `functional_outputs_valid: true` and follow `actual_configuration_file` to the XCP-D TOML for the model, filter and atlas settings.
3. For `skipped_pre_qc_fail`, check `pre_qc.json` beside the pair receipt. For `skipped_insufficient_time`, read the attempt’s `duration_gate.json`. If every run was skipped, the study has a receipt but no published XCP-D dataset. For incomplete runs, inspect `Step05_postprocessing-XCP-D/postprocessing/<config-id>/events.jsonl` and the [error workbook](../../support/docs/00_18_study_folder_by_stage.md#error-workbook).

Compare the successful attempts’ `derivatives/` with the published `Step05_postprocessing-XCP-D/derivatives/xcp_d/`. Check denoised BOLD, ALFF (slow fluctuation amplitude), ReHo (local synchrony) and the regional files for each run.

- `*_stat-mean_timeseries.tsv` contains the mean signal per parcel.
- `*_stat-pearsoncorrelation_relmat.tsv` contains the Pearson connectivity matrix.
- `*_stat-coverage_bold.tsv` identifies parcels with limited coverage.

The study’s `Step05_postprocessing-XCP-D/postprocessing/<config-id>/final_qc_master.tsv` summarizes provisional run outcomes. Use [Step 7](../../🔴07-quality-control/README.md) for cohort review and eligibility.

## Motion and duration

Preliminary QC screens the entire run. Mean framewise displacement (FD) above 0.5 mm or more than 30% of frames above 0.5 mm triggers a motion failure. XCP-D then censors individual frames above 0.3 mm in admitted runs. A frame at 0.4 mm is censored even though it falls below the preliminary cutoff.

## What the XCP-D options do

The [command builder](../code/xcpd_integrated_qc/_04_02_run_xcpd.py) combines `xcpd.json` with fixed options for each run. [XCP-D 26.2.0 option reference](https://xcp-d.readthedocs.io/en/26.2.0/usage.html) · [Denoising workflows](https://xcp-d.readthedocs.io/en/26.2.0/workflows.html)

| Select the input | Meaning in this profile |
|---|---|
| `--mode linc`, `--input-type fmriprep`, `--file-format nifti` | Use LINC with the 2 mm MNI152NLin6Asym NIfTI from sessionwise fMRIPrep. |
| `--participant-label`, `--session-id` (when present), `--task-id rest`, `--bids-filter-file /job/bids_filter.json` | Select the identified participant, visit, task, run and spatial grid. The [container check](../code/xcpd_integrated_qc/_04_03_container_entry.py) requires exactly the expected BOLD and verifies the atlas before starting XCP-D. |
| `--combine-runs n` | Keep a separate censor mask, duration and connectivity matrix for each run. |

| Denoise the BOLD | Meaning in this profile |
|---|---|
| `--dummy-scans auto` | Remove leading volumes through the last fMRIPrep non-steady-state flag before motion censoring. |
| `--despike y` | Attenuate transient voxel intensity spikes before nuisance regression. FD controls frame removal. |
| `--nuisance-regressors 36P` | Regress six motion estimates and mean white-matter, cerebrospinal-fluid and whole-brain signals. Each contributes its value, temporal derivative and both squares. The 36 terms include global signal regression. |
| `--motion-filter-type none`, `--head-radius 50` | Compute FD from unfiltered motion traces. A 50 mm radius converts head rotations to millimetres. |
| `--fd-thresh 0.3`, `--censor-between 0`, `--output-type censored` | Remove frames above 0.3 mm FD. Keep short stretches of low-motion frames. Check the run’s `*_outliers.tsv`. |
| `--min-time 240` | Require 240 seconds of retained signal. At TR = 2 s, 119 volumes give 238 s and trigger a skip. 120 volumes meet the requirement. |
| `--lower-bpf 0.01`, `--upper-bpf 0.08`, `--bpf-order 2` | Apply a 0.01–0.08 Hz Butterworth band-pass with order parameter 2 to BOLD and nuisance traces. Interpolate censored samples during filtering, then omit them. |
| `--smoothing 6` | Write an additional image smoothed with a 6 mm FWHM kernel alongside the unsmoothed output. |

| Produce and check the outputs | Meaning in this profile |
|---|---|
| `--atlases 4S256Parcels`, `--min-coverage 0.5` | Average retained BOLD in each of 256 regions. Mark signals missing for regions with less than half their extent covered. |
| `--output-run-wise-correlations y` | Write one 256 × 256 Pearson correlation matrix per run from the regional time series. Missing regions can produce missing correlations. |
| `--linc-qc y`, `--abcc-qc y` | Produce LINC QC metrics and ABCC summary and motion-threshold outputs. Check `output_validation.json` for run-level evidence. |
| `--output-layout bids`, `--report-output-level root` | Organize derivatives by BIDS entities and write the XCP-D HTML report at the derivative root. The pair’s `qc_report.html` summarizes run QC. |

## Profile changes

The [seeded study profile](../code/xcpd_linc.seeded.example.json) and [standalone example](../code/xcpd_linc.example.json) use pipeline version 1.1.0 and require `qc_policy_version: sessionwise-euler-nss-v1`. For changes to `fd_threshold`, `min_time`, `dummy_scans`, `lower_bpf`, `upper_bpf`, `bpf_order` or `smoothing`, start a new analysis directory and run ID. Keep historical configurations and results with their recorded implementation.

Set `global_signal_regression` to match `nuisance_regressors` (true for 36P). Setting `bandpass` to false adds `--disable-bandpass-filter`. The seeded runner checks XCP-D’s `seeds.master` against `random_seed` (1123 by default). [Runtime options](../../🔴00-installation/docs/00_02_manual_setup.md#read-a-docker-preview)

## Cohort QC

**Initial volumes.** The seeded profile uses `dummy_scans: auto`. Removal extends through the last non-steady-state flag. Flags must be finite and binary. The standalone example uses `dummy_scans: 0` and blocks runs with flagged volumes. Use `auto` or a sufficient count in a new configuration. Output QC checks actual removal against confounds, motion masks and retained counts. The 36P model handles nuisance signals separately. [Mehta et al. (2024), §§2.6 and 2.9](https://doi.org/10.1162/imag_a_00257)

**Euler numbers.** Score the actual reconstruction for each session. Reject conflicting identities or measurements. Repeated BOLD runs count once per reconstruction. Transform each session’s mean Euler number E to √max(0, −E). Values from zero through two map to zero. Nonfinite values and values above two require correction. For each site, take the median of participant medians to give each participant equal weight. Flag individual visits more than five units above the site reference.

**Small sites.** The project requires 10 distinct participants by default (`euler_min_reference_subjects`, minimum 3). For a smaller site, record `euler_visual_qc_status=pass`, an anatomical reason in `euler_visual_qc_reason`, reviewer and date in `visual_review.tsv`, plus any required general review. This route applies only to insufficient reference size. [Rosen et al. (2018)](https://pubmed.ncbi.nlm.nih.gov/29278774/) supports reconstruction-specific review. The sample size and cutoff are project choices.

**MRIQC.** Missing or nonfinite required metrics and unestimable thresholds leave decisions pending. The runner checks `qc_metrics_complete` when supplied. Known quantitative or visual failures exclude the run even when other measures are pending.

<a id="why-this-profile-uses-03-mm-for-frame-censoring"></a>

## Evidence for the 0.3 mm cutoff

The 2024 XCP-D methods paper reports 0.3 mm as the default. In version 26.2.0, `--fd-thresh auto` is the default. It disables FD censoring in LINC mode and selects 0.3 mm in ABCD and HBCD modes. This profile explicitly passes `--mode linc --fd-thresh 0.3`. [Mehta et al., §2.13](https://doi.org/10.1162/imag_a_00257) · [26.2.0 option reference](https://xcp-d.readthedocs.io/en/26.2.0/usage.html#censoring-and-scrubbing-options) · [26.2.0 mode defaults](https://github.com/PennLINC/xcp_d/blob/26.2.0/xcp_d/cli/parser.py) · [Seeded study profile](../code/xcpd_linc.seeded.example.json)

| Study | Individual frames | Whole scans or participants |
|---|---|---|
| Chan et al. (2021), longitudinal aging study at the Knight Alzheimer Disease Research Center | Censored frames with FD >0.3 mm and the frames between two flagged frames fewer than five frames apart. | Used 100 retained frames per session to estimate connectivity. [Methods](https://doi.org/10.1038/s43587-021-00125-4) |
| Rittmo et al. (2026), ADNI cohort | Censored frames with FD >0.5 mm along with one preceding and two subsequent frames. | Applied mean FD >0.3 mm or maximum FD >3 mm over the scan as participant exclusion criteria. [ADNI imaging methods](https://doi.org/10.1038/s41593-026-02402-0) |

The optimal ADNI cutoff remains an empirical question. For sensitivity analysis, compare 0.3 mm, 0.5 mm and no FD censoring with the same nuisance model and filter. Report retained duration, group counts and estimated group differences in connectivity for each setting.

## Methods references

The [evidence record](../../support/docs/00_09_stage_evidence.md#stage-10) distinguishes published methods from project safeguards. Scientific inclusion requires cohort review.

[Mehta et al. (2024)](https://doi.org/10.1162/imag_a_00257) · [Ciric et al. (2017)](https://doi.org/10.1016/j.neuroimage.2017.03.020) · [Parkes et al. (2018)](https://doi.org/10.1016/j.neuroimage.2017.12.073) · [Hallquist et al. (2013)](https://doi.org/10.1016/j.neuroimage.2013.05.116) · [Rosen et al. (2018)](https://doi.org/10.1016/j.neuroimage.2017.12.059)
