# Audit eligibility

## Read the inclusion table

Match `inclusion/inclusion_audit.tsv` to imaging decisions by EPI Image ID. Require both imaging inclusion and `INCLUSION_STATUS=eligible`. `retained_sessions.tsv` also lists pending rows.

Check `pending_qc.tsv`, `held_sessions.tsv` and `excluded_sessions.tsv`. Metadata review leaves `ANALYSIS_READY=False`.

## Run a standalone check

From `RS-fMRI+T1/`, use [manual paths](../../🔴00-installation/docs/00_02_manual_setup.md#paths-for-a-manual-run), source QC, [clinical results](06_04_validate_clinical_matches.md) and [slice timing evidence](06_00_review_cohort.md#slice-timing-evidence). Add `--conversion-failures FILE` for reviewed failures.

```sh
python 🔴07-quality-control/code/optional/clinical_review/06_07_validate_inclusion.py \
  --source-qc "$DATA/Step01_selection/source-qc" --clinical "$RESULTS/qc/clinical" \
  --confirmed-st-absence "$DATA/Step01_selection/1.clinical-data/confirmed-st-absence.csv" \
  --output-dir "$RESULTS/qc/inclusion"
```

## Sources

[ADNI imaging–diagnosis answer](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=2401) · [ADNI diagnosis-code answer](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=1756) · [Rutherford et al. (2026)](https://doi.org/10.21203/rs.3.rs-11132707/v1) · [evidence record](../../support/docs/00_09_stage_evidence.md#stage-9-b)
