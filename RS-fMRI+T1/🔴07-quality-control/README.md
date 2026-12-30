# 🟥 Step 7 · Review scan quality and clinical eligibility

## 🟩 Purpose

Review imaging quality across the pooled cohort and assess clinical eligibility for included scans.

## 🟩 Input

- Imaging — MRIQC measures, XCP-D results, the pair mapping, [phase-encoding evidence](docs/06_00_review_cohort.md#phase-encoding-review) and [R packages](../🔴00-installation/docs/step7_r_packages.md).
- Clinical review — age and source QC evidence from the Step 4A records or the merged archives, `DXSUM.csv` and `PTDEMOG.csv` in `LONI_download/clindata/`, and [`review/confirmed-st-absence.csv`](docs/06_00_review_cohort.md#slice-timing-evidence). For older archives, supply reviewed `--scan-links` and `--source-qc` as needed.

<a id="run"></a>

## 🟩 Run

Use the same `BASE_DIR`. Set `STEP_NAME` before the first run and keep it for retries. Run the blocks in the same shell, pausing for review between them.

### 🟨 Compute cohort MRIQC flags

Use the batch parent from Step 6 or the single study folder. Run `iqms` once for the complete cohort.

```sh
# 1. Set the common parent directory
BASE_DIR="/path/to/parent"

# 2. Set the repository, study and output folder name
REPO="$BASE_DIR/adni-data-pipeline"
ADNI_WORK_DIR="$BASE_DIR/adni-work"
STEP_NAME="Step07"

# 3. Compute cohort flags and preview decisions
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴07-quality-control/code/06_00_review_cohort.py" \
  "$ADNI_WORK_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME" iqms &&
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴07-quality-control/code/06_00_review_cohort.py" \
  "$ADNI_WORK_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME" preview
```

### 🟨 Review flagged scans

Open `Step07/postprocessing/<config-id>/review-preview.tsv`. [Resolve flagged scans](docs/06_00_review_cohort.md#review-options) in `visual_review.tsv` and repeat only `preview` until the pending count is zero.

### 🟨 Finalize imaging decisions

**Finalization cannot be undone.** Continue only when the entire cohort has been reviewed.

```sh
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴07-quality-control/code/06_00_review_cohort.py" \
  "$ADNI_WORK_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME" finalize --cohort-complete
```

### 🟨 Assess clinical eligibility

Open the `final_qc_master.tsv` named by `Step07/finalization.json`. Run `clinical` only if at least one row has `final_qc_status=include`.

```sh
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴07-quality-control/code/06_00_review_cohort.py" \
  "$ADNI_WORK_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME" clinical
```

<a id="output"></a>

## 🟩 Output

Match EPI Image IDs to [`Step07/inclusion/inclusion_audit.tsv`](docs/06_05_audit_eligibility.md). Keep only included runs with `INCLUSION_STATUS=eligible`. The metadata audit leaves `ANALYSIS_READY=False`.

## 🟩 Next

[Step 8](../🔴08-export/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
