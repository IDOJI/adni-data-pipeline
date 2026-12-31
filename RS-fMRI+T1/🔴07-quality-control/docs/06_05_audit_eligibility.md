# Audit eligibility

## Read the inclusion table

Match `Step07_quality-control/inclusion/inclusion_audit.tsv` to final imaging decisions by the BOLD scan’s Image ID (EPI Image ID). Use `INCLUSION_STATUS=eligible` only for runs included by imaging review. `retained_sessions.tsv` also includes pending rows.

Review `pending_qc.tsv`, `held_sessions.tsv` and `excluded_sessions.tsv` for unresolved evidence and exclusions. Metadata review leaves `ANALYSIS_READY=False`.

## Run a standalone check

From `RS-fMRI+T1/`, use the [manual paths](../../🔴00-installation/docs/00_02_manual_setup.md#paths-for-a-manual-run), source QC bundle, [clinical results](06_04_validate_clinical_matches.md) and [reviewed slice timing file](06_00_review_cohort.md#slice-timing-evidence). For reviewed conversion failures, append `--conversion-failures FILE`.

```sh
python 🔴07-quality-control/code/_06_07_validate_inclusion.py \
  --source-qc "$DATA/Step01_selection/source-qc" --clinical "$RESULTS/qc/clinical" \
  --confirmed-st-absence "$DATA/Step01_selection/1.clinical-data/confirmed-st-absence.csv" \
  --output-dir "$RESULTS/qc/inclusion"
```

## Sources

[ADNI imaging–diagnosis answer](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=2401) · [ADNI diagnosis-code answer](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=1756) · [Rutherford et al. (2026)](https://doi.org/10.21203/rs.3.rs-11132707/v1) · [evidence record](../../support/docs/00_09_stage_evidence.md#stage-9-b)
