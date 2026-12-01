# 🟥 06 · Review the cohort

## 🟩 Overview

Review image quality across the completed cohort, then link eligible scans to clinical assessments.

## 🟩 Compute cohort MRIQC flags

From `RS-fMRI/` after [setup](../support/docs/00_04_setup.md), replace the study folder in the BIDS path below and compute the cohort MRIQC flags.

```sh
BIDS="/absolute/path/to/my ADNI study/02-bids/rawdata"
.venv/bin/python 06-quality-control/code/06_00_review_cohort.py "$BIDS" iqms
```

## 🟩 Finalize imaging decisions

Inspect the flags and complete `visual_review.tsv` from stage 04. Once cohort review is complete, finalize the imaging decisions.

```sh
.venv/bin/python 06-quality-control/code/06_00_review_cohort.py "$BIDS" finalize --cohort-complete
```

## 🟩 Assess clinical eligibility

For clinical eligibility, supply `DXSUM.csv` and `PTDEMOG.csv` in `LONI_download/clindata/` and complete `review/confirmed-st-absence.csv`.

```sh
.venv/bin/python 06-quality-control/code/06_00_review_cohort.py "$BIDS" clinical
```

[Code](code/) · [Guide](docs/06_00_review_cohort.md)

We kept 06.03, 06.05 and 06.10 unchanged and adapted 06.02, 06.04 and 06.08–06.09 from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
