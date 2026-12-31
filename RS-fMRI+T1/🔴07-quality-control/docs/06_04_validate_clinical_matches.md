# Validate clinical matches

Match the nearest diagnosis within 28 days. Review `clinical_validation.tsv`, demographic and source-row audits, and `artifact.json` for missing evidence, conflicts and ties.

## Run a standalone check

From `RS-fMRI+T1/`, use [manual paths](../../🔴00-installation/docs/00_02_manual_setup.md#paths-for-a-manual-run), one [finalization](06_00_review_cohort.md) and the original clinical tables for the data freeze.

```sh
python 🔴07-quality-control/code/optional/clinical_review/06_06_validate_clinical.py \
  --included "$DATA/Step01_selection/1.clinical-data/final_included_runs.tsv" --scan-links "$DATA/Step01_selection/1.clinical-data/clinical_scan_links.tsv" \
  --dxsum "$DATA/Step01_selection/1.clinical-data/DXSUM.csv" \
  --ptdemog "$DATA/Step01_selection/1.clinical-data/PTDEMOG.csv" \
  --max-dx-days 28 --dx-direction nearest --output-dir "$RESULTS/qc/clinical"
```

A dementia label alone does not establish AD etiology.

## Sources

[ADNI imaging–diagnosis answer](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=2401) · [ADNI diagnosis-code answer](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=1756) · [ADNI dementia-etiology answer](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=209) · [evidence record](../../support/docs/00_09_stage_evidence.md#stage-9-a)

Numeric LONI IDs allow one I/i prefix and leading zeros. Review malformed, conflicting or reused IDs.
