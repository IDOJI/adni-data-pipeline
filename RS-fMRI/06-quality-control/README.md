# 🟥 06 · Review scan quality and clinical eligibility

## 🟩 Overview

Review image quality across the completed cohort, then link eligible scans to clinical assessments.

## 🟩 Set local paths

Set `REPO` to your code checkout. Set `ADNI_WORK_DIR` to the same private work folder used in stage 01 (the folder containing `01-selection/`). Run the blocks in the same terminal.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
BIDS="$ADNI_WORK_DIR/02-bids/rawdata"
RSFMRI="$REPO/RS-fMRI"
[ -e "$REPO/.git" ] || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
```

On first use, [install the Python environment](../support/docs/00_03_installation.md#install-the-python-environment) and [set up the study folder](../support/docs/00_04_setup.md#choose-a-home-for-your-data).

## 🟩 Compute cohort MRIQC flags

Install R and the [cohort QC packages](../support/docs/00_03_installation.md#stage-software) before computing the flags.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/06-quality-control/code/06_00_review_cohort.py" "$BIDS" iqms
```

## 🟩 Finalize imaging decisions

Inspect the flags and complete `visual_review.tsv` from stage 04. Once cohort review is complete, finalize the imaging decisions.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/06-quality-control/code/06_00_review_cohort.py" "$BIDS" finalize --cohort-complete
```

## 🟩 Assess clinical eligibility

For clinical eligibility, supply `DXSUM.csv` and `PTDEMOG.csv` in `LONI_download/clindata/` and complete `review/confirmed-st-absence.csv`.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/06-quality-control/code/06_00_review_cohort.py" "$BIDS" clinical
```

[Code](code/) · [Guide](docs/06_00_review_cohort.md)

We kept 06.03, 06.05 and 06.10 unchanged and adapted 06.02, 06.04 and 06.08–06.09 from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
