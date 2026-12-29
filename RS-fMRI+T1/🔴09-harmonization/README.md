# 🟥 Step 9 · Harmonize connectivity with ComBat

## 🟩 Purpose

Optionally adjust connectivity for scanner effects using one eligible scan per participant.

## 🟩 Input

[Final imaging and clinical decisions](../🔴07-quality-control/README.md#output), XCP-D 4S256 connectivity and coverage, and [`review/scanners.tsv`](docs/07_01_fit_fc_harmonization.md#prepare-private-inputs) for at least two scanner groups. Each group needs five or more selected participants.

For a merged cohort, use the joint Step 7 finalization and the original XCP-D results in the merged study. Step 9 verifies each source configuration against the common processing policy before reading connectivity.

<a id="run"></a>

## 🟩 Run

### 🟨 Audit scanner groups

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴09-harmonization/code/07_00_harmonize.py" "$ADNI_WORK_DIR" audit
```

### 🟨 Fit ComBat

Review `decisions.tsv` and `batch_design.tsv` in `04-harmonization/audit/`. Fit only if `artifact.json` reports `audit_passed` and you approve the scanner groups.

```sh
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴09-harmonization/code/07_00_harmonize.py" "$ADNI_WORK_DIR" fit
```

<a id="output"></a>

## 🟩 Output

`04-harmonization/fit/fc.npz` contains the original and adjusted connectivity. [Check `diagnostics.json`](docs/07_01_fit_fc_harmonization.md#outputs-and-interpretation) for changes in scanner effects and biological associations.

## 🟩 Next

[Pipeline overview](../README.md#steps-and-commands)

# 🟥 References

[Guides](docs/) · [Code](code/)
