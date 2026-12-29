# 🟥 Step 7 · Review scan quality and clinical eligibility

## 🟩 Purpose

Review imaging quality across the pooled cohort and assess clinical eligibility for included scans.

## 🟩 Input

- Imaging — MRIQC measures, XCP-D results, the pair mapping, [phase-encoding evidence](docs/06_00_review_cohort.md#phase-encoding-review) and [R packages](../🔴00-installation/docs/00_01_software.md#r-packages).
- Clinical review — merged age and source QC evidence for new archive sets, `DXSUM.csv` and `PTDEMOG.csv` in `LONI_download/clindata/`, and [`review/confirmed-st-absence.csv`](docs/06_00_review_cohort.md#slice-timing-evidence). For older archives, supply reviewed `--scan-links` and `--source-qc` as needed.

<a id="run"></a>

## 🟩 Run

### 🟨 Compute cohort MRIQC flags

Run `iqms` once for the complete cohort.

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴07-quality-control/code/06_00_review_cohort.py" "$ADNI_WORK_DIR" iqms &&
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴07-quality-control/code/06_00_review_cohort.py" "$ADNI_WORK_DIR" preview
```

### 🟨 Review flagged scans

Open `03-imaging/postprocessing/<config-id>/review-preview.tsv`. [Resolve flagged scans](docs/06_00_review_cohort.md#review-options) in `visual_review.tsv` and repeat only `preview` until the pending count is zero.

### 🟨 Finalize imaging decisions

**Finalization cannot be undone.** Continue only when the entire cohort has been reviewed.

```sh
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴07-quality-control/code/06_00_review_cohort.py" "$ADNI_WORK_DIR" finalize --cohort-complete
```

### 🟨 Assess clinical eligibility

Open the `final_qc_master.tsv` named by `03-imaging/finalization.json`. Run `clinical` only if at least one row has `final_qc_status=include`.

```sh
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴07-quality-control/code/06_00_review_cohort.py" "$ADNI_WORK_DIR" clinical
```

<a id="output"></a>

## 🟩 Output

Match EPI Image IDs to [`03-imaging/inclusion/inclusion_audit.tsv`](docs/06_05_audit_eligibility.md). Keep only included runs with `INCLUSION_STATUS=eligible`. The metadata audit leaves `ANALYSIS_READY=False`.

## 🟩 Next

[Step 8](../🔴08-export/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
