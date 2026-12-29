# 🟥 Step 9 · Harmonize connectivity with ComBat

## 🟩 Purpose

Optionally adjust connectivity for scanner effects using one eligible scan per participant.

## 🟩 Input

[Final imaging and clinical decisions](../🔴07-quality-control/README.md#output), XCP-D 4S256 connectivity and coverage, and [`review/scanners.tsv`](docs/07_01_fit_fc_harmonization.md#prepare-private-inputs) for at least two scanner groups. Each group needs five or more selected participants.

For a merged cohort, use the joint Step 7 finalization and the original XCP-D results in the merged study. Step 9 verifies each source configuration against the common processing policy before reading connectivity.

<a id="run"></a>

## 🟩 Run

Use the same `BASE_DIR`. Set `STEP_NAME` before the first run and keep it for retries. Run the blocks in the same shell, pausing for review between them.

### 🟨 Audit scanner groups

```sh
# 1. Set the common parent directory
BASE_DIR="/path/to/parent"

# 2. Set the repository, study and output folder name
REPO="$BASE_DIR/adni-data-pipeline"
ADNI_WORK_DIR="$BASE_DIR/adni-work"
STEP_NAME="Step09"

# 3. Audit scanner groups
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴09-harmonization/code/07_00_harmonize.py" \
  "$ADNI_WORK_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME" audit
```

### 🟨 Fit ComBat

Review `decisions.tsv` and `batch_design.tsv` in `Step09/audit/`. Fit only if `artifact.json` reports `audit_passed` and you approve the scanner groups.

```sh
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴09-harmonization/code/07_00_harmonize.py" \
  "$ADNI_WORK_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME" fit
```

<a id="output"></a>

## 🟩 Output

`Step09/fit/fc.npz` contains the original and adjusted connectivity. [Check `diagnostics.json`](docs/07_01_fit_fc_harmonization.md#outputs-and-interpretation) for changes in scanner effects and biological associations.

## 🟩 Next

[Pipeline overview](../README.md#steps-and-commands)

# 🟥 References

[Guides](docs/) · [Code](code/)
