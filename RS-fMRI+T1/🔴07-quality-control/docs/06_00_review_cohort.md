# Resolve cohort reviews

[Run Step 7](../README.md#run) · [Scripts](../code/)

## Review options

Read `review_reason` in `review-preview.tsv`. In the same folder, edit only the review fields of `visual_review.tsv`. Keep the identity columns intact. Enter `pass`, `fail` or `pending`, a reason, `reviewer` and `review_date`.

| Flag | Inspect | Status and reason fields |
|---|---|---|
| Visual review | Masks, registration and the linked reports | `visual_qc_status`, `visual_qc_reason` |
| `euler_qc_status=insufficient_reference` | Anatomical surfaces | `euler_visual_qc_status`, `euler_visual_qc_reason` |
| `phase_qc_status=mismatch` | [Original JSON and Mayo direction](#phase-encoding-review) | `phase_review_status`, `phase_review_reason` |

Repeat only `preview` after editing. Check the pending count. Earlier versions are in `manual_review_history/`.

For missing MRIQC flags, check `Step07_quality-control/cohort-iqms/`. If the flags are elsewhere, pass the same `--mriqc-flags FILE` to `preview` and `finalize`.

**Finalization closes the imaging review permanently.** Use `--allow-pending` only to leave unresolved runs out of clinical review. If the clinical command fails after finalization, correct the inputs and rerun only `clinical`.

## Slice timing evidence

Prepare `shared-review/confirmed-st-absence.csv` after checking the source images. Use one row per confirmed absence, with `ST_STATUS=confirmed_absent` and a traceable `EVIDENCE_REF`. A missing sidecar alone is insufficient. Use just the header if review confirms zero exclusions.

```csv
IMAGE_ID,PTID,MRI_STUDY_DATE,ST_STATUS,EVIDENCE_REF
```

## Phase-encoding review

Both `preview` and `finalize` check each published Image ID pair against the binding used for preprocessing. For a single study, the check reads the verified BOLD JSON and the Mayo GO/2 and MRIQC tables referenced by the Step 1 selection receipt. Keep these inputs and the Step 4A records at their bound paths. For a merged cohort, Step 7 reads the phase comparison saved in the archive and checks the transferred evidence. A changed fingerprint stops the review.

The check matches acquisition identities and uses the NIfTI orientation to express Mayo AP or PA in the same signed voxel coordinates as `PhaseEncodingDirection`. Read `phase_json_direction`, `phase_mayo_direction`, `phase_expected_direction`, the source row numbers and `phase_qc_reason` in `review-preview.tsv`. The final master retains these fields.

| `phase_qc_status` | Meaning | Effect on inclusion |
|---|---|---|
| `match` | The original JSON agrees with the mapped Mayo direction. | Other QC rules apply. |
| `mismatch` | The original JSON and the mapped Mayo direction differ. | Hold inclusion for a separate phase review. |
| `not_comparable` | No independent direction is available, the match is ambiguous or orientation is uncertain. This includes ADNI3 records without directional evidence. | Record the reason and continue other QC checks. |
| `restored` | The original direction was missing and the verified sidecar uses a Step 4A Mayo repair. | Leave the original JSON direction blank. Other QC rules apply. |

A documented `pass` clears the mismatch hold. A `fail` excludes the run. An incomplete phase decision stays pending even when visual QC passes. Other exclusions remain in force.

## Review a merged study

For a [merged study](../../README.md#archive-commands), the archive retains the phase comparison and original configuration IDs for each binding. Verify the transferred raw inputs, IQMs and processing evidence. Recompute cohort IQM flags and decisions together. Clinical review uses the archived source QC and scan ages. For earlier archives missing this evidence, supply a combined source QC registry (`--source-qc`) and reviewed scan links with age (`--scan-links`) as needed.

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
