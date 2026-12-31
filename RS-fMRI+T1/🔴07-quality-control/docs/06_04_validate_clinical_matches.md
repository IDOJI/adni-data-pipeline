# Validate clinical matches

Match each scan to the nearest diagnosis within 28 days. Check `clinical_validation.tsv`, the demographic and source-row audits, and `artifact.json` for missing evidence, inconsistent demographics and ties.

## Run a standalone check

From `RS-fMRI+T1/`, use the [manual paths](../../🔴00-installation/docs/00_02_manual_setup.md#paths-for-a-manual-run) and files from the same [cohort finalization](06_00_review_cohort.md). The example assumes the two reviewed tables are in `$DATA/Step01_selection/1.clinical-data/`. Use the original clinical tables for your data freeze.

```sh
python 🔴07-quality-control/code/_06_06_validate_clinical.py \
  --included "$DATA/Step01_selection/1.clinical-data/final_included_runs.tsv" --scan-links "$DATA/Step01_selection/1.clinical-data/clinical_scan_links.tsv" \
  --dxsum "$DATA/Step01_selection/1.clinical-data/DXSUM.csv" \
  --ptdemog "$DATA/Step01_selection/1.clinical-data/PTDEMOG.csv" \
  --max-dx-days 28 --dx-direction nearest --output-dir "$RESULTS/qc/clinical"
```

A dementia label alone does not establish AD etiology.

## Sources

[ADNI imaging–diagnosis answer](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=2401) · [ADNI diagnosis-code answer](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=1756) · [ADNI dementia-etiology answer](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=209) · [evidence record](../../support/docs/00_09_stage_evidence.md#stage-9-a)

Image IDs use the same numeric LONI identifier rule as source QC. One optional I/i prefix and leading zeros are normalized. Malformed or conflicting IDs and reuse across runs are reported for review.
