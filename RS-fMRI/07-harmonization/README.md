# 🟥 07 · Harmonize connectivity

## 🟩 Overview

Audit scanner groups for the stage 06 cohort using the reviewed scanner map in `review/scanners.tsv`.

## 🟩 Audit the scanner groups

From `RS-fMRI/` after [setup](../support/docs/00_04_setup.md), replace the study folder in the BIDS path below.

```sh
BIDS="/absolute/path/to/my ADNI study/02-bids/rawdata"
.venv/bin/python 07-harmonization/code/07_00_harmonize.py "$BIDS" audit
```

## 🟩 Fit ComBat

Review `decisions.tsv` and `batch_design.tsv` in `04-harmonization/audit/`. After the audit reports `audit_passed` and you have approved the scanner groups, fit ComBat.

```sh
.venv/bin/python 07-harmonization/code/07_00_harmonize.py "$BIDS" fit
```

[Code](code/) · [Guide](docs/07_00_harmonize.md)
