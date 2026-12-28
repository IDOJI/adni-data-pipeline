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

[Script roles, inputs and outputs](../code/README.md)

## 🟩 Code relationships

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project · Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

### 🟨 Cohort review commands

The entry point dispatches one action. Preview and finalization use cohort IQM flags, visual review and phase-encoding checks. Clinical assessment reads the finalized cohort.

[![The cohort review entry dispatches iqms, finalize or clinical. The clinical validators exchange the matched visit table.](../../../.github/diagrams/06_00_code_commands.png)](../../../.github/diagrams/06_00_code_commands.png)

[Mermaid source](../../../.github/diagrams/06_00_code_commands.mmd) · [Dispatcher](../../04-preprocessing/code/sessionwise_preprocessing/_03_01_imaging.py) · [Shared coordinator](../../support/start/_imaging.py)

### 🟨 Standalone QC and reporting tools

The XCP-D backend also uses functions from 06_02 and 06_03 to measure motion and Euler numbers.

[![Motion and Euler summaries feed standalone inclusion decisions. Included sessions feed clinical timelines. A separate counts table summarizes attrition. A separate utility checks usable duration.](../../../.github/diagrams/06_00_code_utilities.png)](../../../.github/diagrams/06_00_code_utilities.png)

[Mermaid source](../../../.github/diagrams/06_00_code_utilities.mmd)

[All stage guides](./)
