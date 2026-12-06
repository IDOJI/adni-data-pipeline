# 🟥 Step 8 · Harmonize connectivity across scanners with ComBat

<a id="input"></a>

## 🟩 Input

Use the reviewed cohort from Step 7, its verified connectivity matrices and the scanner labels in `review/scanners.tsv`.

<a id="run"></a>

## 🟩 Run

Set the paths below and run the commands in the same terminal. The commands use the Python environment under `$REPO/RS-fMRI`. [Python setup instructions](../support/docs/00_03_installation.md#install-the-python-environment)

- **`REPO`** — the existing local `adni-data-pipeline` folder that contains `RS-fMRI/`.
- **`ADNI_WORK_DIR`** — the private study folder that holds the reviewed cohort and scanner labels.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
```

<a id="audit-the-scanner-groups"></a>

### 🟨 Audit scanner groups

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/07-harmonization/code/07_00_harmonize.py" "$ADNI_WORK_DIR" audit
```

<a id="fit-combat"></a>

### 🟨 Fit ComBat

Review `decisions.tsv` and `batch_design.tsv` in `04-harmonization/audit/`. Fit after the audit reports `audit_passed` and you have approved the scanner groups.

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/07-harmonization/code/07_00_harmonize.py" "$ADNI_WORK_DIR" fit
```

<a id="results"></a>

## 🟩 Results

`04-harmonization/audit/` holds the scanner audit and design. `04-harmonization/fit/fc.npz` contains both original and harmonized connectivity.

## 🟩 Code and guides

[Code](code/) · [Stage guide](docs/07_00_harmonize.md) · [All guides](docs/)
