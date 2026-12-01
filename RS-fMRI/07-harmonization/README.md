# 🟥 07 · Harmonize connectivity across scanners with ComBat

## 🟩 Overview

Audit scanner groups for the stage 06 cohort using the reviewed scanner map in `review/scanners.tsv`.

## 🟩 Set local paths

Set `REPO` to your local checkout or its new location and `STUDY` to your private study folder outside the repository. Run the blocks in the same terminal.

```sh
REPO="$HOME/adni-data-pipeline"
STUDY="/absolute/path/to/my ADNI study"
BIDS="$STUDY/02-bids/rawdata"
RSFMRI="$REPO/RS-fMRI"
[ -e "$REPO/.git" ] || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
```

On first use, [install the Python environment](../support/docs/00_03_installation.md#install-the-python-environment) and [set up the study folder](../support/docs/00_04_setup.md#choose-a-home-for-your-data).

## 🟩 Audit the scanner groups

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/07-harmonization/code/07_00_harmonize.py" "$BIDS" audit
```

## 🟩 Fit ComBat

Review `decisions.tsv` and `batch_design.tsv` in `04-harmonization/audit/`. After the audit reports `audit_passed` and you have approved the scanner groups, fit ComBat.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/07-harmonization/code/07_00_harmonize.py" "$BIDS" fit
```

[Code](code/) · [Guide](docs/07_00_harmonize.md)
