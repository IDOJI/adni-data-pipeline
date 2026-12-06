# 🟥 07 · Harmonize connectivity across scanners with ComBat

<a id="input"></a>

## 🟩 Input

Use the stage 06 reviewed cohort, its verified connectivity matrices and the scanner labels in `review/scanners.tsv`.

<a id="run"></a>

## 🟩 Run

Set `REPO` and `ADNI_WORK_DIR` to your local paths and run the blocks in the same terminal. On a new checkout, [install the Python environment](../support/docs/00_03_installation.md#install-the-python-environment) after cloning.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
BIDS="$ADNI_WORK_DIR/02-bids/rawdata"
RSFMRI="$REPO/RS-fMRI"
[ -e "$REPO/.git" ] || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
```

<a id="audit-the-scanner-groups"></a>

### 🟨 Audit scanner groups

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/07-harmonization/code/07_00_harmonize.py" "$BIDS" audit
```

<a id="fit-combat"></a>

### 🟨 Fit ComBat

Review `decisions.tsv` and `batch_design.tsv` in `04-harmonization/audit/`. Fit after the audit reports `audit_passed` and you have approved the scanner groups.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/07-harmonization/code/07_00_harmonize.py" "$BIDS" fit
```

<a id="results"></a>

## 🟩 Results

`04-harmonization/audit/` holds the scanner audit and design. `04-harmonization/fit/fc.npz` contains both original and harmonized connectivity.

## 🟩 Code and guides

[Code](code/) · [Stage guide](docs/07_00_harmonize.md) · [All guides](docs/)
