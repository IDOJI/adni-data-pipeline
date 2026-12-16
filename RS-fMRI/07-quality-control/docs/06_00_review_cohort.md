# 06 · Review scan quality and clinical eligibility

[Run this stage](../README.md)

Use `iqms` and `preview` to identify required reviews before finalization. Inspect masks, alignment and surfaces. Record each decision with its reviewer and date in `visual_review.tsv`. Check `review-preview.tsv` again after editing. Once imaging decisions are final, supply `DXSUM.csv`, `PTDEMOG.csv` and the reviewed `review/confirmed-st-absence.csv` for clinical eligibility. Compare the final imaging master with `03-imaging/inclusion/inclusion_audit.tsv`. [Clinical inclusion](06_05_audit_eligibility.md) · [Step 8 · Harmonize connectivity across scanners with ComBat](../../08-harmonization/README.md)

## Phase-encoding review

For a [merged study](../../README.md#archive-commands), packing captures the phase comparison from each original binding. Joint review verifies the transferred raw inputs, IQMs and processing evidence and retains the source configuration IDs. Recompute cohort IQM flags and review decisions together. Clinical review requires the combined source QC registry and reviewed scan links with age, supplied with `--source-qc` and `--scan-links`.

Both `preview` and `finalize` check each published Image ID pair against the binding used for preprocessing. The check reads the verified BOLD JSON and the Step 1 Mayo GO/2 and MRIQC sources even when Step 3 ran without `--mayo-qc`. Keep these files at their recorded paths. A changed fingerprint stops the review.

The check matches acquisition identities and uses the NIfTI orientation to express Mayo AP or PA in the same signed voxel coordinates as `PhaseEncodingDirection`. Read `phase_json_direction`, `phase_mayo_direction`, `phase_expected_direction`, the source row numbers and `phase_qc_reason` in `review-preview.tsv`. The final master retains these fields.

| `phase_qc_status` | Meaning | Effect on inclusion |
|---|---|---|
| `match` | The original JSON agrees with the mapped Mayo direction. | Other QC rules apply. |
| `mismatch` | The original JSON and the mapped Mayo direction differ. | Hold inclusion for a separate phase review. |
| `not_comparable` | No independent direction is available, the match is ambiguous or orientation is uncertain. This includes ADNI3 records without directional evidence. | Record the reason and continue other QC checks. |
| `restored` | The original direction was missing and the verified sidecar uses a Step 3 Mayo repair. | Leave the original JSON direction blank. Other QC rules apply. |

For a mismatch, inspect the acquisition evidence and edit only the review fields in `visual_review.tsv`. Record `phase_review_status`, a nonblank `phase_review_reason`, `reviewer` and `review_date`. A documented `pass` clears this hold. A documented `fail` excludes the run. An incomplete decision remains pending even when visual QC passes. Existing processing failures and exclusions still apply. Repeat `preview` before finalizing. With `--allow-pending`, pending runs remain outside the included runs and clinical handoff.

## Scripts

<!-- scripts -->
| Order | Code | Task | Input | Output |
|---|---|---|---|---|
| 06.00 | <a id="script-06-00"></a>[06_00_review_cohort.py](../code/06_00_review_cohort.py) | Compute cohort MRIQC flags, preview or finalize imaging decisions, or check clinical eligibility. | Cohort derivatives and reviews | QC and inclusion records |
| 06.01 | <a id="script-06-01"></a>[06_01_motion_duration.py](../code/06_01_motion_duration.py) | Calculate usable scan duration and frame masks from motion confounds. | Confounds and repetition time | Retained duration and frame masks |
| 06.02 | <a id="script-06-02"></a>[06_02_summarize_motion_from_confounds.py](../code/06_02_summarize_motion_from_confounds.py) | Summarize framewise displacement for each fMRIPrep run. | Confounds table | Motion metrics |
| 06.03 | <a id="script-06-03"></a>[06_03_extract_euler_from_freesurfer.py](../code/06_03_extract_euler_from_freesurfer.py) | Extract a FreeSurfer Euler number for each hemisphere. | Surface reconstruction logs | Hemisphere Euler values |
| 06.04 | <a id="script-06-04"></a>[06_04_finalize_inclusion.py](../code/06_04_finalize_inclusion.py) | Combine motion, Euler numbers and MRIQC flags into session inclusion decisions. | Motion, surfaces and QC | Imaging decisions |
| 06.05 | <a id="script-06-05"></a>[06_05_build_imaging_input.py](../code/06_05_build_imaging_input.py) | Add participant IDs, scan dates and nearest diagnoses to included sessions. | Imaging and clinical sources | Linked visit table |
| 06.06 | <a id="script-06-06"></a>[06_06_validate_clinical.py](../code/06_06_validate_clinical.py) | Match included scans to clinical assessments by participant and date. | Scan dates and assessments | Clinical eligibility |
| 06.07 | <a id="script-06-07"></a>[06_07_validate_inclusion.py](../code/06_07_validate_inclusion.py) | Audit eligibility using source QC, clinical matches and confirmed exclusions. | Clinical and imaging evidence | Inclusion audit |
| 06.08 | <a id="script-06-08"></a>[06_08_collect_sample_sizes.py](../code/06_08_collect_sample_sizes.py) | Count participants and sessions retained at each pipeline stage. | Stage records | Stage counts |
| 06.09 | <a id="script-06-09"></a>[06_09_make_sample_size_table.py](../code/06_09_make_sample_size_table.py) | Tabulate participants and sessions retained or dropped at each stage. | Sample-size manifest | Sample-size table |
| 06.10 | <a id="script-06-10"></a>[06_10_plot_clinical_visits.py](../code/06_10_plot_clinical_visits.py) | Plot imaging dates and matched clinical visits on participant timelines. | Clinical and scan dates | Participant timelines |
<!-- /scripts -->

## 🟩 Code relationships

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project · Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

### 🟨 Cohort review commands

The entry point dispatches one action. Preview and finalization use cohort IQM flags, visual review and phase-encoding checks. Clinical assessment reads the finalized cohort.

[![The cohort review entry dispatches iqms, finalize or clinical. The clinical validators exchange the matched visit table.](../../../.github/diagrams/06_00_code_commands.png)](../../../.github/diagrams/06_00_code_commands.png)

[Mermaid source](../../../.github/diagrams/06_00_code_commands.mmd) · [Dispatcher](../../04-preprocessing/code/sessionwise_preprocessing/03_01_imaging.py) · [Shared coordinator](../../support/start/support/imaging.py)

### 🟨 Standalone QC and reporting tools

The XCP-D backend also uses functions from 06_02 and 06_03 to measure motion and Euler numbers.

[![Motion and Euler summaries feed standalone inclusion decisions. Included sessions feed clinical timelines and stage counts. A separate utility checks usable duration.](../../../.github/diagrams/06_00_code_utilities.png)](../../../.github/diagrams/06_00_code_utilities.png)

[Mermaid source](../../../.github/diagrams/06_00_code_utilities.mmd)

[All stage guides](./)
