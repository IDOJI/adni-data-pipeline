# Prepare scanner labels and interpret ComBat results

[Run Step 9](../README.md#run) · [Study design and evidence](07_02_fc_harmonization_evidence.md)

## Prepare private inputs

Set `PREVIOUS_STEP` to the folder name used for `STEP_NAME` in Step 8. The [Run block](../README.md#run) passes `$ADNI_WORK_DIR/$PREVIOUS_STEP` to `--export-dir`. Step 9 checks the recorded folder and looks for a table manifest or BIDS dataset description under `analysis/<config-id>/` for the final QC configuration. It reads the FC matrices and coverage from the verified XCP-D archives. The study command also supports omitting `--export-dir` when working directly from those archives.

Save one reviewed row per BOLD scan, keyed by EPI Image ID, in `Step01_selection/1.clinical-data/scanners.tsv`. Use the [final imaging decisions](../../🔴07-quality-control/docs/06_00_review_cohort.md), [clinical eligibility](../../🔴07-quality-control/docs/06_05_audit_eligibility.md) and [verified XCP-D results](../../🔴05-postprocessing-XCP-D/docs/04_01_denoise_and_check_results.md#verify) from the same cohort.

```tsv
image_id	ptid	date	site	scanner	review_ref	preprocessing_profile	pair_dir	tie_choice_ref
I901	999_S_9999	2020-01-01	999	scanner-A	Step01_selection/1.clinical-data/log-001	surface-seed1123-omp1	/private/synthetic/pair-001	Step01_selection/1.clinical-data/tie-001
```

- Keep leading zeros in `site`. Identify the physical scanner or scanner epoch from logs or validated acquisition metadata. Record that evidence in `review_ref`.
- Use the same `preprocessing_profile` only after comparing fMRIPrep space, resolution and processing options. The program checks the runner hash, container digest and XCP-D configuration.
- The last two columns are optional. Supply `pair_dir` for a moved native archive. For merged cohorts, leave it blank or give the exact result path in the merged study. Use `tie_choice_ref` on the chosen acquisition when two eligible scans tie for the earliest date.

Keep the scanner map under the same `ADNI_WORK_DIR` used in Steps 7 and 8. For a cohort [merged from participant ZIPs](../../🔴06-archive-merge/README.md), complete joint Step 7 review first. The joint master identifies the cohort with `config_id` and each original run with `source_config_id`. Step 9 checks the finalization record, merge receipt, session mapping and archived pair records. It compares the original XCP-D settings with the merged policy, including the thread count. Host paths may differ. The program uses the verified source ID to locate each FC matrix and coverage table, and records the source configuration IDs in `artifact.json`.

## Review the audit

1. **Identity** — Match participant, Image ID and date to the archived run, even for older session labels. Check `decisions.tsv` for clinical, imaging, identity or file verification failures.
2. **Connectivity** — Require the 256 labels in order, adequate archived coverage, symmetry, a unit diagonal and finite correlations. An off-diagonal value of ±1 blocks the Fisher transform and holds the observation.
3. **Selection** — Check the earliest eligible acquisition per participant. Unresolved date ties hold the participant. Resolve ambiguous runs for the same Image ID at the source.
4. **Design** — Require at least two site/scanner groups with at least five selected participants each. Inspect age ranges and sex and diagnosis counts in `batch_design.tsv`. Check design rank, residual degrees of freedom, covariate variation and edge variance. A full-rank model can still have poor overlap.

A blocked audit records the reasons in `artifact.json`. Use `--inclusion`, `--final-qc` or `--scanners` to change input locations. Use the same inputs for `audit` and `fit`. For every repeated audit or fit, select a fresh destination, for example `audit --output "$ADNI_WORK_DIR/Step09_harmonization/audit-2"`.

## Outputs and interpretation

The cross-sectional model fits parametric empirical-Bayes ComBat to 32,640 unique Fisher-z edges per participant. It models scanner location and scale while preserving continuous age and categorical sex and diagnosis. [Prediction and repeated visits](07_02_fc_harmonization_evidence.md#adni-batch-and-covariate-design) need separate designs.

| File | Check |
|---|---|
| `decisions.tsv`, `attrition.tsv` | Decisions and counts by site, scanner and diagnosis. Counts across strata may overlap. A blank scanner indicates missing identity. |
| `cohort.tsv`, `edges.tsv` | Participant order and zero-based upper-triangle edge order. |
| `fc.npz` | Participant × edge arrays `raw_r`, `raw_z`, `adjusted_z` and `adjusted_r`. |
| `model.npz` | Batch levels and ComBat location and scale estimates. |
| `diagnostics.json`, `edge_coefficients.npz` | Batch and biological coefficients before and after adjustment, and within-batch residual dispersion. |
| `artifact.json` | Status, blocking reasons, cohort design, versions, source revision and file hashes. |

To reconstruct a correlation matrix, mirror the edges and set its diagonal to 1. Check for negative eigenvalues before using a method that requires a positive semidefinite matrix. [Evaluate the fit](07_02_fc_harmonization_evidence.md#harmonization-evaluation-and-acceptance) against the study aims.

## Run a standalone configuration

For the optional standalone command, copy the [example JSON](../code/fc_harmonization.example.json) outside Git. Use absolute paths. Prepare `audit.json` and `fit.json` with matching inputs and separate, new `output_dir` folders outside the inputs and pair archives.

| Field | Value |
|---|---|
| `inclusion_dir` | Folder containing `inclusion_audit.tsv` and its `artifact.json`. |
| `final_qc` | Finalized `final_qc_master.tsv` beside `summary.json` with matching counts. |
| `config_id` | Configuration ID in the final QC master. For merged cohorts use the joint review ID. |
| `merged_study` | For merged cohorts only, the absolute `ADNI_WORK_DIR` used in Step 7. The command follows the registered Step 6 cohort or reads a standalone merged cohort directly. |
| `scanner_map` | Path to the reviewed scanner TSV. |
| `min_batch_size` | Five in the study command. Standalone configurations require a justified minimum of at least two. |

From `RS-fMRI+T1/` in the [Step 0 environment](../../🔴00-installation/README.md#run), run the audit first.

```sh
python support/workflow/00_03_inspect_pipeline.py harmonize-fc --config /private/study/audit.json --audit-only
```

Inspect `summary.status` in `artifact.json`. If `blocked`, resolve the reported evidence or design issues. Continue only after `audit_passed` and manual review.

```sh
python support/workflow/00_03_inspect_pipeline.py harmonize-fc --config /private/study/fit.json
```

Expect `fitted`. A blocked fit exits with a nonzero status.

## Sources

[Method register](../../support/docs/00_09_stage_evidence.md#stage-14) · [neuroCombat](https://github.com/Jfortin1/neuroCombat) 0.2.12. Repository tests use synthetic cohorts.
