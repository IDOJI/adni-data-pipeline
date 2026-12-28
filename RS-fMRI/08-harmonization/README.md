# 🟥 Step 8 · Harmonize connectivity across scanners with ComBat

## 🟩 Purpose

Optionally adjust functional connectivity (FC) for site and scanner effects with ComBat. This workflow uses one eligible scan per person for cross-sectional comparisons.

<a id="input"></a>

## 🟩 Required inputs

Supply [Step 7](../07-quality-control/README.md) imaging and clinical decisions, verified XCP-D 4S256 connectivity and coverage, and [reviewed scanner labels](docs/07_01_fit_fc_harmonization.md#prepare-private-inputs) in `review/scanners.tsv`. The study command requires at least two scanner groups with five or more participants each.

<a id="run"></a>

## 🟩 Run

[Set up Python](../support/docs/00_03_installation.md#install-the-python-environment) once. Use the same [study folder](../support/docs/00_04_setup.md) throughout. These defaults preserve paths already set in this terminal.

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
```

<a id="audit-the-scanner-groups"></a>

### 🟨 Audit scanner groups

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/08-harmonization/code/07_00_harmonize.py" "$ADNI_WORK_DIR" audit
```

<a id="fit-combat"></a>

### 🟨 Fit ComBat

Review `decisions.tsv` and `batch_design.tsv` in `04-harmonization/audit/`. Continue only after the audit reports `audit_passed` and you approve the scanner groups.

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/08-harmonization/code/07_00_harmonize.py" "$ADNI_WORK_DIR" fit
```

<a id="results"></a>

## 🟩 Expected outputs

`04-harmonization/fit/fc.npz` contains original and adjusted connectivity. Use `cohort.tsv` and `edges.tsv` in the same folder for row and edge order.

## 🟩 Verify

Check `diagnostics.json` and compare scanner effects and biological associations before and after adjustment. Inspect covariate overlap across scanners. A successful fit alone does not establish suitability for inference.

## 🟩 Next step

Review [model assumptions and interpretation](docs/07_01_fit_fc_harmonization.md#outputs-and-interpretation) before group analysis. Prediction and repeated-visit analyses require separate designs. [Return to the study overview](../README.md#steps-and-commands).

<a id="code-and-guides"></a>

# 🟥 References

[Code](code/) · [Stage guide](docs/07_00_harmonize.md) · [All guides](docs/)
