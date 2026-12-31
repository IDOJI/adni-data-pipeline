# Resolve cohort reviews

[Run Step 7](../README.md#run) · [Scripts](../code/)

<a id="run-options"></a>

## Run options

In the [Run block](../README.md#run), uncomment the desired lines in `review_cohort`. Use one output folder for all commands.

| Command | Option | Use |
|---|---|---|
| All | `--input-dir` | Check the selected input against study records. Default · automatic discovery. |
| All | `--step-dir` | Set `STEP_NAME` for a custom output folder. Default · `Step07_quality-control`. |
| All | `--help` | Print usage and exit. |
| `preview`, `finalize` | `--mriqc-flags` | Use the same reviewed MRIQC table for both commands. |
| `finalize` | `--cohort-complete` | Required after full cohort review. |
| `finalize` | `--allow-pending` | Keep unresolved runs out of clinical review. |
| `clinical` | `--final-qc` | Final master with `summary.json`, `final_included_runs.tsv` and scan links. Default · path in `finalization.json`. |
| `clinical` | `--tables` | Folder with `DXSUM.csv` and `PTDEMOG.csv`. |
| `clinical` | `--st-absence` | [Reviewed slice timing CSV](#slice-timing-evidence). |
| `clinical` | `--source-qc` | Verified source QC directory. |
| `clinical` | `--scan-links` | Audited scan links with acquisition ages. |
| `clinical` | `--conversion-failures` | Reviewed conversion exclusions CSV. |

## Choose the input and output folders

Set `REPO` to the absolute repository path. For an explicit input, set `INPUT_DIR` and enable `--input-dir`.

| Input | `ADNI_WORK_DIR` | `INPUT_DIR` |
|---|---|---|
| [Registered Step 6 merge](../../🔴06-archive-merge/README.md) | Analysis workspace | `$ADNI_WORK_DIR/$PREVIOUS_STEP/cohort` |
| Standalone merge | Cohort folder | `$ADNI_WORK_DIR` |
| Direct Step 5 review | Original study | `$ADNI_WORK_DIR/Step05_postprocessing-XCP-D` |

Use the recorded folder names for custom paths.

## Run the review in order

1. Run `iqms` once. The block starts `preview` on success.
2. Edit `visual_review.tsv` and repeat `preview` after each change.
3. Review the entire cohort before [finalization](#review-options).
4. Run `clinical` only with at least one included run.

For external flags, enable `--mriqc-flags`, comment out `review_cohort iqms && review_cohort preview` and run `review_cohort preview` alone.

## Cross-date pairs

`iqms` or review with external flags checks each BOLD scan once, including shared T1w pairs. `cross-date-pairs.tsv` lists different-date pairs by largest absolute gap, with participant, session, IDs and dates.

`interval_days` equals T1w date minus BOLD date. Negative means T1w first. Positive means BOLD first. Same-day pairs produce no rows. Date differences alone do not exclude scans.

## Review options

In `postprocessing/<config-id>/`, read `review_reason` in `review-preview.tsv`. Edit only review fields in `visual_review.tsv`. Enter `pass`, `fail` or `pending`, a reason, `reviewer` and `review_date`.

| Flag | Inspect | Status and reason fields |
|---|---|---|
| Visual review | Masks, registration and the linked reports | `visual_qc_status`, `visual_qc_reason` |
| `euler_qc_status=insufficient_reference` | Anatomical surfaces | `euler_visual_qc_status`, `euler_visual_qc_reason` |
| `phase_qc_status=mismatch` | [Original JSON and Mayo direction](#phase-encoding-review) | `phase_review_status`, `phase_review_reason` |

Repeat `preview` and check pending counts. See `manual_review_history/` for earlier edits and `cohort-iqms/all_IQMs_with_QC_flags_clean.tsv` for local flags.

**Finalization closes review permanently.** Run `review_cohort finalize --cohort-complete` after full review. Add `--allow-pending` only to leave unresolved runs out.

Follow `finalization.json` → `final_qc` to `final_qc_master.tsv`. Run `review_cohort clinical` only if a row has `final_qc_status=include`. For clinical errors, correct inputs and rerun only `clinical`.

<a id="clinical-inputs"></a>

## Clinical inputs

Use `Step01_selection/1.clinical-data/` for clinical tables and `confirmed-st-absence.csv`. Explicit paths take priority, then workspace files, then merged records when every ZIP includes them.

Direct reviews use scan ages and QC from the verified Step 3 mapping, legacy participant record or Step 4A binding. For missing evidence, supply `--scan-links` and `--source-qc`.

## Slice timing evidence

After checking source images, add one row per confirmed absence with `ST_STATUS=confirmed_absent` and a traceable `EVIDENCE_REF`. A missing sidecar alone is insufficient. Use the header alone for zero exclusions.

```csv
IMAGE_ID,PTID,MRI_STUDY_DATE,ST_STATUS,EVIDENCE_REF
```

## Phase-encoding review

Preview and finalization check published pairs against preprocessing inputs. Direct reviews compare BOLD JSON with Mayo GO/2 and MRIQC rows from participant records or Step 4A. Merged reviews use archived comparisons. Changed fingerprints stop review.

NIfTI orientation maps Mayo AP/PA to signed voxel directions. Check `phase_json_direction`, `phase_mayo_direction`, `phase_expected_direction`, source rows and `phase_qc_reason` in the preview or final master.

| `phase_qc_status` | Meaning | Effect on inclusion |
|---|---|---|
| `match` | The original JSON agrees with the mapped Mayo direction. | Other QC rules apply. |
| `mismatch` | The original JSON and the mapped Mayo direction differ. | Hold inclusion for a separate phase review. |
| `not_comparable` | No independent direction is available, the match is ambiguous or orientation is uncertain. This includes ADNI3 records without directional evidence. | Record the reason and continue other QC checks. |
| `restored` | The original direction was missing and the verified sidecar uses a Step 4A Mayo repair. | Leave the original JSON direction blank. Other QC rules apply. |

A documented pass clears the mismatch hold. Failure excludes the run. Incomplete decisions stay pending. Other exclusions still apply.

## Review a merged study

Check `imaging_review` in `archive-merge.json`. Start with `pending_review`. For `storage_only`, merge again with complete imaging evidence. Step 7 verifies transferred inputs, IQMs, phase comparisons and configuration IDs across the cohort.

## Code relationships

Green · [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) adaptations. Solid arrows · dependencies. Dotted arrows · data or settings.

### Cohort review commands

[![The cohort review command prepares IQM flags, previews or finalizes imaging decisions, and checks clinical eligibility against matched visits.](../../../.github/diagrams/06_00_code_commands.png)](../../../.github/diagrams/06_00_code_commands.png)

[Mermaid source](../../../.github/diagrams/06_00_code_commands.mmd) · [Cohort review](../code/internal/_06_11_cohort_review.py) · [MRIQC flags](../code/internal/06_08_mriqc_outliers.R) · [Imaging decisions](../../support/pipeline/_xcpd_review.py)

### Standalone QC and reporting tools

The standalone tools and XCP-D use the same [motion and Euler calculations](../../support/pipeline/_imaging_metrics.py).

[![Motion and Euler summaries feed standalone inclusion decisions. Included sessions feed clinical timelines. A separate counts table summarizes attrition. A separate utility checks usable duration.](../../../.github/diagrams/06_00_code_utilities.png)](../../../.github/diagrams/06_00_code_utilities.png)

[Mermaid source](../../../.github/diagrams/06_00_code_utilities.mmd)
