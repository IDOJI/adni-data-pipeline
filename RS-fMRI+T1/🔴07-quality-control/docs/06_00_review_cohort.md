# Resolve cohort reviews

[Run Step 7](../README.md#run) · [Scripts](../code/)

<a id="run-options"></a>

## Choose the input and output folders

In the [Run block](../README.md#run), set `REPO` to the absolute repository path. After merging one or more participant ZIPs in [Step 6](../../🔴06-archive-merge/README.md), set `ADNI_WORK_DIR` to the separate analysis workspace and `PREVIOUS_STEP` to the registered Step 6 folder name. For a standalone merged cohort, use the cohort directory itself as `ADNI_WORK_DIR`. For direct review after Step 5, use the original study folder. Keep clinical tables and review files under the chosen `ADNI_WORK_DIR`.

Step 7 looks up the recorded Step 6 cohort or Step 5 output automatically. To set paths explicitly, remove the leading `#` from the corresponding line in `review_cohort`.

- `--input-dir` checks the selected path against the study records before creating the output folder. Use `INPUT_DIR="$ADNI_WORK_DIR/$PREVIOUS_STEP/cohort"` for a registered merge or `INPUT_DIR="$ADNI_WORK_DIR"` for a standalone merged cohort. For direct review after Step 5, use the recorded Step 5 folder.
- `--step-dir` selects the output folder directly inside the study. New reviews use `Step07_quality-control` by default. To choose another name, edit `STEP_NAME` and uncomment this option. Use the same folder for all four commands.
- `--help` prints command usage and exits.

## Run the review in order

1. Run `iqms` once to compute MRIQC flags and check acquisition dates. The README command starts `preview` after `iqms` succeeds.
2. Read `review-preview.tsv`, edit `visual_review.tsv` and repeat `preview` after each edit. See [review decisions](#review-options).
3. When the full cohort has been reviewed, run one [finalization command](#review-options).
4. If the finalized master includes at least one run, run `clinical` with the [clinical inputs](#clinical-inputs).

To use reviewed external flags, uncomment `--mriqc-flags` in the `preview|finalize` section and set the table path. Comment out `review_cohort iqms && review_cohort preview` and run `review_cohort preview` alone. The function passes the same file to both `preview` and `finalize`.

## Cross-date pairs

The `iqms` command checks all pairs entering Step 7 from the merged cohort or a single study. Each BOLD scan counts once, even when several BOLD scans share a T1w. If you supply external flags with `--mriqc-flags`, the review command performs the same check. Repeating the review reuses the same report.

When dates differ, `cross-date-pairs.tsv` in the Step 7 folder lists the participant, BIDS session, both Image IDs, both dates and `interval_days` (T1w date minus BOLD date). The largest absolute differences appear first. For example, a January 1 T1w paired with a January 29 BOLD scan has an interval of −28 days.

The report covers both recorded and date-based pairings before QC decisions. It omits same-day pairs and scans that never reached imaging review. It does not apply a second pairing window or change eligibility.

## Review options

Open `$ADNI_WORK_DIR/$STEP_NAME/postprocessing/<config-id>/review-preview.tsv` and read `review_reason`. In the same folder, edit only the review fields of `visual_review.tsv`. Keep the identity columns intact. Enter `pass`, `fail` or `pending`, a reason, `reviewer` and `review_date`.

| Flag | Inspect | Status and reason fields |
|---|---|---|
| Visual review | Masks, registration and the linked reports | `visual_qc_status`, `visual_qc_reason` |
| `euler_qc_status=insufficient_reference` | Anatomical surfaces | `euler_visual_qc_status`, `euler_visual_qc_reason` |
| `phase_qc_status=mismatch` | [Original JSON and Mayo direction](#phase-encoding-review) | `phase_review_status`, `phase_review_reason` |

Repeat only `preview` after editing. Check the pending count. Earlier versions are in `manual_review_history/`.

The local flag table is `cohort-iqms/all_IQMs_with_QC_flags_clean.tsv` under the Step 7 output folder.

**Finalization closes the imaging review permanently.** The required `--cohort-complete` option confirms review of the full cohort. Use `finalize --cohort-complete` when all decisions are complete. Add `--allow-pending` only to leave unresolved runs out of clinical review. Open `finalization.json` in the Step 7 folder and follow its `final_qc` path to `final_qc_master.tsv`. Run `clinical` only if at least one row has `final_qc_status=include`. If the clinical command fails after finalization, correct the inputs and rerun only `clinical`.

<a id="clinical-inputs"></a>

## Clinical inputs

Uncomment any combination of the following options in the `clinical` section of the Run block. They apply only to `review_cohort clinical`.

When every participant ZIP contains the optional clinical records from Step 6, `clinical` can use the merged participant rows and any available auxiliary tables. Explicit `--tables` and `--st-absence` paths take precedence, followed by existing workspace inputs and then the merged copies.

For direct review after Step 5, Step 7 reads scan ages and source QC from the Step 3 mapping verified by Step 4B, a legacy participant record or the matching Step 4A binding. Use `--scan-links` and `--source-qc` to supply reviewed inputs when the study lacks this evidence.

| Option | Input |
|---|---|
| `--final-qc` | A cohort-finalized `final_qc_master.tsv` with its companion `summary.json`, `final_included_runs.tsv` and scan links. By default Step 7 reads the master from `finalization.json`. |
| `--tables` | Directory containing `DXSUM.csv` and `PTDEMOG.csv`. Step 7 checks `Step01_selection/1.clinical-data/` in the workspace first. |
| `--st-absence` | Reviewed CSV of [confirmed slice-timing absences](#slice-timing-evidence). Step 7 checks `Step01_selection/1.clinical-data/confirmed-st-absence.csv` in the workspace first. |
| `--source-qc` | Verified source QC directory when the study or archive lacks the required evidence. |
| `--scan-links` | Audited scan links with age at acquisition. Use these when archived scan ages are missing. |
| `--conversion-failures` | CSV of reviewed conversion exclusions to include in the eligibility audit. |

## Slice timing evidence

Prepare `Step01_selection/1.clinical-data/confirmed-st-absence.csv` after checking the source images. Use one row per confirmed absence, with `ST_STATUS=confirmed_absent` and a traceable `EVIDENCE_REF`. A missing sidecar alone is insufficient. Use just the header if review confirms zero exclusions.

```csv
IMAGE_ID,PTID,MRI_STUDY_DATE,ST_STATUS,EVIDENCE_REF
```

## Phase-encoding review

Both `preview` and `finalize` check each published Image ID pair against the inputs used for preprocessing. For a single study, Step 7 compares the verified BOLD JSON with the Mayo GO/2 and MRIQC rows saved in the participant records or the Step 4A binding. Older bindings may still reference the original QC tables. For a merged cohort, Step 7 reads the phase comparison saved in the archive and checks the transferred evidence. A changed fingerprint stops the review.

The check matches acquisition identities and uses the NIfTI orientation to express Mayo AP or PA in the same signed voxel coordinates as `PhaseEncodingDirection`. Read `phase_json_direction`, `phase_mayo_direction`, `phase_expected_direction`, the source row numbers and `phase_qc_reason` in `review-preview.tsv`. The final master retains these fields.

| `phase_qc_status` | Meaning | Effect on inclusion |
|---|---|---|
| `match` | The original JSON agrees with the mapped Mayo direction. | Other QC rules apply. |
| `mismatch` | The original JSON and the mapped Mayo direction differ. | Hold inclusion for a separate phase review. |
| `not_comparable` | No independent direction is available, the match is ambiguous or orientation is uncertain. This includes ADNI3 records without directional evidence. | Record the reason and continue other QC checks. |
| `restored` | The original direction was missing and the verified sidecar uses a Step 4A Mayo repair. | Leave the original JSON direction blank. Other QC rules apply. |

A documented `pass` clears the mismatch hold. A `fail` excludes the run. An incomplete phase decision stays pending even when visual QC passes. Other exclusions remain in force.

## Review a merged study

Check `archive-merge.json` in the merged cohort. Start Step 7 when `imaging_review` is `pending_review`. A `storage_only` result requires a new merge with complete imaging evidence before review. Step 7 checks the transferred raw inputs, IQMs, phase comparisons and original configuration IDs, then evaluates the merged cohort together.

Clinical review uses the source QC and scan ages carried by the participant ZIPs. Supply a combined source QC registry (`--source-qc`) and reviewed scan links with age (`--scan-links`) when these records are missing. This also applies to earlier archives. Prepare the clinical tables and confirmed slice-timing decisions before packing them or supply them in the analysis workspace.

## Code relationships

The motion, Euler, inclusion, visit and table utilities include work from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3), shown in green. Solid arrows show code dependencies and dotted arrows show data or settings.

### Cohort review commands

The `iqms` action computes MRIQC flags for the whole cohort. Preview and finalization combine these flags with visual review and phase-encoding checks. Clinical assessment reads the finalized cohort.

[![The cohort review command prepares IQM flags, previews or finalizes imaging decisions, and checks clinical eligibility against matched visits.](../../../.github/diagrams/06_00_code_commands.png)](../../../.github/diagrams/06_00_code_commands.png)

[Mermaid source](../../../.github/diagrams/06_00_code_commands.mmd) · [Cohort review](../code/_06_11_cohort_review.py) · [MRIQC flags](../code/06_08_mriqc_outliers.R) · [Imaging decisions](../../support/pipeline/_xcpd_review.py)

### Standalone QC and reporting tools

The standalone tools and XCP-D use the same [motion and Euler calculations](../../support/pipeline/_imaging_metrics.py).

[![Motion and Euler summaries feed standalone inclusion decisions. Included sessions feed clinical timelines. A separate counts table summarizes attrition. A separate utility checks usable duration.](../../../.github/diagrams/06_00_code_utilities.png)](../../../.github/diagrams/06_00_code_utilities.png)

[Mermaid source](../../../.github/diagrams/06_00_code_utilities.mmd)
