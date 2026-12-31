# Prepare scanner labels and interpret ComBat results

[Run Step 9](../README.md#run) · [Study design and evidence](07_02_fc_harmonization_evidence.md)

<a id="run-options"></a>

## Run options

Set absolute paths for `REPO` and Step 8’s `ADNI_WORK_DIR`. Use the same inputs for `audit` and `fit`.

| Option | Use |
|---|---|
| `--export-dir` | Set `PREVIOUS_STEP` to the recorded Step 8 folder. Step 9 checks for a manifest or BIDS description under `analysis/<config-id>/`. |
| `--step-dir` | Set `STEP_NAME` for the Step 9 folder. Default · `Step09_harmonization` with separate `audit/` and `fit/`. |
| `--inclusion` | Override the Step 7 `inclusion/` folder containing `inclusion_audit.tsv` and `artifact.json`. |
| `--final-qc` | Override the master from `finalization.json` with a finalized `final_qc_master.tsv` beside `summary.json`. |
| `--scanners` | Override `Step01_selection/1.clinical-data/scanners.tsv` with a reviewed map. |
| `--output` | Choose a new directory for one command. Use a fresh path on every repeat. |
| `--help` | Print usage and exit. |

Uncomment optional inputs inside `harmonize_fc`. For a repeat, use the [Run block](../README.md#run) example `harmonize_fc audit --output "$ADNI_WORK_DIR/$STEP_NAME/audit-2"`.

## Prepare private inputs

Use matching [imaging decisions](../../🔴07-quality-control/docs/06_00_review_cohort.md), [clinical eligibility](../../🔴07-quality-control/docs/06_05_audit_eligibility.md) and [XCP-D results](../../🔴05-postprocessing-XCP-D/docs/04_01_denoise_and_check_results.md#verify). Step 9 reads FC and coverage from the original archives. Direct CLI use can omit `--export-dir`.

Save one reviewed row per BOLD scan in `scanners.tsv`, keyed by EPI Image ID.

```tsv
image_id	ptid	date	site	scanner	review_ref	preprocessing_profile	pair_dir	tie_choice_ref
I901234	999_S_9999	2020-01-01	999	scanner-A	Step01_selection/1.clinical-data/log-001	surface-seed1123-omp1	/private/synthetic/pair-001	Step01_selection/1.clinical-data/tie-001
```

- Keep leading zeros in `site`. Identify the scanner or epoch from logs or validated metadata and cite it in `review_ref`.
- Match `preprocessing_profile` only after checking space, resolution and options. Step 9 verifies runner hashes, image digests and XCP-D settings.
- Optional · Use `pair_dir` for a moved archive. For merged cohorts, leave it blank or use the exact merged path. Use `tie_choice_ref` on the chosen scan in an earliest-date tie.

For [merged cohorts](../../🔴06-archive-merge/README.md), use joint Step 7 decisions. Step 9 checks the merge receipt, mapping and source records against the common policy, including thread count. The master links `config_id` to each `source_config_id`. See `artifact.json` for source IDs.

## Review the audit

| Check | Review |
|---|---|
| Identity | Match PTID, Image ID and date. Inspect `decisions.tsv` for eligibility, identity or file failures. |
| Connectivity | Check 256 ordered labels, coverage, finite values, symmetry and unit diagonal. Off-diagonal ±1 blocks Fisher transformation. |
| Selection | Confirm the earliest eligible scan per participant. Resolve ambiguous runs at the source. Unresolved ties stay held. |
| Design | Check `batch_design.tsv` for age overlap, sex and diagnosis counts. Require at least two groups and five participants per group. Check rank, residual degrees of freedom, covariate variation and edge variance. |

Check `summary.status` in `audit/artifact.json`. If `blocked`, resolve the listed problems and repeat the audit. Run `fit` only after `audit_passed` and manual approval of the groups.

## Outputs and interpretation

Parametric empirical Bayes ComBat adjusts scanner location and scale across 32,640 Fisher-z edges while preserving age, sex and diagnosis. [Prediction and repeated visits](07_02_fc_harmonization_evidence.md#adni-batch-and-covariate-design) need separate designs.

| File | Check |
|---|---|
| `decisions.tsv`, `attrition.tsv` | Decisions and counts by site, scanner and diagnosis. Counts across strata may overlap. A blank scanner indicates missing identity. |
| `cohort.tsv`, `edges.tsv` | Participant order and zero-based upper-triangle edge order. |
| `fc.npz` | Participant × edge arrays `raw_r`, `raw_z`, `adjusted_z` and `adjusted_r`. |
| `model.npz` | Batch levels and ComBat location and scale estimates. |
| `diagnostics.json`, `edge_coefficients.npz` | Batch and biological coefficients before and after adjustment, and within-batch residual dispersion. |
| `artifact.json` | Status, blocking reasons, cohort design, versions, source revision and file hashes. |

Mirror the edges and set the diagonal to 1. Check eigenvalues if the next method requires positive semidefiniteness. [Evaluate the fit](07_02_fc_harmonization_evidence.md#harmonization-evaluation-and-acceptance)

## Run a standalone configuration

Copy the [example JSON](../code/fc_harmonization.example.json) outside Git. Use absolute paths and matching inputs in `audit.json` and `fit.json`. Choose separate new `output_dir` folders outside inputs and archives.

| Field | Value |
|---|---|
| `inclusion_dir` | Folder containing `inclusion_audit.tsv` and its `artifact.json`. |
| `final_qc` | Finalized `final_qc_master.tsv` beside `summary.json` with matching counts. |
| `config_id` | Configuration ID in the final QC master. For merged cohorts use the joint review ID. |
| `merged_study` | For merged cohorts, use Step 7’s `ADNI_WORK_DIR` for a registered or standalone merge. |
| `scanner_map` | Path to the reviewed scanner TSV. |
| `min_batch_size` | Five in the study command. Standalone configurations require a justified minimum of at least two. |

From `RS-fMRI+T1/` in the [Step 0 environment](../../🔴00-installation/README.md#run), run the audit first.

```sh
python support/workflow/00_03_inspect_pipeline.py harmonize-fc --config /private/study/audit.json --audit-only
```

Check `summary.status` in `artifact.json`. Proceed only after `audit_passed` and manual approval.

```sh
python support/workflow/00_03_inspect_pipeline.py harmonize-fc --config /private/study/fit.json
```

Expect `fitted`. A blocked fit exits with a nonzero status.

## Sources

[Method register](../../support/docs/00_09_stage_evidence.md#stage-14) · [neuroCombat](https://github.com/Jfortin1/neuroCombat) 0.2.12. Repository tests use synthetic cohorts.
