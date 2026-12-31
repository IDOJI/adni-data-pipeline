# 🟥 Step 7 · Scripts

| Origin<br>🟢 statMIND<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [06_00_review_cohort.py](06_00_review_cohort.py) | **Default** · entry point | [Compute MRIQC flags, preview or finalize imaging review, or check clinical eligibility.](#script-06-00) |
| 🟡 | [_06_11_cohort_review.py](_06_11_cohort_review.py) | **Default** | [Prepare cohort IQMs, apply review decisions and link included scans to clinical records.](#script-06-11) |
| 🟢 | [06_08_mriqc_outliers.R](06_08_mriqc_outliers.R) | **Default** · IQMs | [Flag session-level outliers in cohort MRIQC metrics.](#script-06-08) |
| 🟡 | [_06_06_validate_clinical.py](_06_06_validate_clinical.py) | **Default** | [Match included scans to clinical assessments by participant and date.](#script-06-06) |
| 🟡 | [_06_07_validate_inclusion.py](_06_07_validate_inclusion.py) | **Default** | [Audit eligibility using source QC, clinical matches and confirmed exclusions.](#script-06-07) |
| 🟢 | [_06_02_summarize_motion_from_confounds.py](_06_02_summarize_motion_from_confounds.py) | As needed · Standalone motion QC | [Summarize framewise displacement for each fMRIPrep run.](#script-06-02) |
| 🟢 | [_06_03_extract_euler_from_freesurfer.py](_06_03_extract_euler_from_freesurfer.py) | As needed · Standalone Euler QC | [Extract a FreeSurfer Euler number for each hemisphere.](#script-06-03) |
| 🟢 | [_06_04_finalize_inclusion.py](_06_04_finalize_inclusion.py) | As needed · Standalone imaging QC | [Combine motion, Euler numbers and MRIQC flags into session inclusion decisions.](#script-06-04) |
| 🟡 | [06_01_motion_duration.py](06_01_motion_duration.py) | As needed · Standalone motion QC | [Calculate usable scan duration and frame masks from motion confounds.](#script-06-01) |
| 🟢 | [06_05_build_imaging_input.py](06_05_build_imaging_input.py) | As needed · Standalone clinical linkage | [Add participant IDs, scan dates and nearest diagnoses to included sessions.](#script-06-05) |
| 🟢 | [_06_09_make_sample_size_table.py](_06_09_make_sample_size_table.py) | As needed · Cohort counts | [Tabulate participants and sessions retained or dropped at each stage.](#script-06-09) |
| 🟢 | [06_10_plot_clinical_visits.py](06_10_plot_clinical_visits.py) | As needed · [Clinical visit plots](../docs/06_03_link_clinical_scores.md) | [Plot imaging dates and matched clinical visits on participant timelines.](#script-06-10) |

<a id="script-06-00"></a>

## 🟩 [06_00_review_cohort.py](06_00_review_cohort.py)

Use `--input-dir` to specify the merged Step 6 cohort or the Step 5 folder for a single study. Run `iqms` for the full cohort, `preview` for each review cycle, `finalize` for imaging decisions and `clinical` for eligibility.

<a id="script-06-11"></a>

## 🟩 [_06_11_cohort_review.py](_06_11_cohort_review.py)

Report EPI–T1w date differences once for the cohort. Combine the flagged scans and visual decisions in the final QC master. Check clinical eligibility for included scans.

<a id="script-06-08"></a>

## 🟩 [06_08_mriqc_outliers.R](06_08_mriqc_outliers.R)

Cohort IQMs → Outlier flags.

<a id="script-06-02"></a>

## 🟩 [_06_02_summarize_motion_from_confounds.py](_06_02_summarize_motion_from_confounds.py)

Confounds table → Motion metrics.

<a id="script-06-03"></a>

## 🟩 [_06_03_extract_euler_from_freesurfer.py](_06_03_extract_euler_from_freesurfer.py)

Surface reconstruction logs → Hemisphere Euler values.

<a id="script-06-04"></a>

## 🟩 [_06_04_finalize_inclusion.py](_06_04_finalize_inclusion.py)

Motion, surfaces and QC → Imaging decisions.

<a id="script-06-06"></a>

## 🟩 [_06_06_validate_clinical.py](_06_06_validate_clinical.py)

Scan dates and assessments → Clinical eligibility.

<a id="script-06-07"></a>

## 🟩 [_06_07_validate_inclusion.py](_06_07_validate_inclusion.py)

Clinical and imaging evidence → Inclusion audit.

<a id="script-06-01"></a>

## 🟩 [06_01_motion_duration.py](06_01_motion_duration.py)

Confounds and repetition time → Retained duration and frame masks.

<a id="script-06-05"></a>

## 🟩 [06_05_build_imaging_input.py](06_05_build_imaging_input.py)

Imaging and clinical sources → Linked visit table.

<a id="script-06-09"></a>

## 🟩 [_06_09_make_sample_size_table.py](_06_09_make_sample_size_table.py)

Sample-size manifest → Sample-size table.

<a id="script-06-10"></a>

## 🟩 [06_10_plot_clinical_visits.py](06_10_plot_clinical_visits.py)

Clinical and scan dates → Participant timelines.
