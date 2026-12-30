# 🟥 Step 7 · Review scan quality and clinical eligibility

## 🟩 Purpose

Review imaging quality across the pooled cohort and assess clinical eligibility for included scans.

## 🟩 Input

- Imaging — MRIQC measures, XCP-D results, the pair mapping, [phase-encoding evidence](docs/06_00_review_cohort.md#phase-encoding-review) and [R packages](../🔴00-installation/docs/step7_r_packages.md).
- Clinical review — age and source QC evidence from the Step 4A records or the merged archives, `DXSUM.csv` and `PTDEMOG.csv` in `shared-clindata/`, and [`shared-review/confirmed-st-absence.csv`](docs/06_00_review_cohort.md#slice-timing-evidence). For older archives, supply reviewed `--scan-links` and `--source-qc` as needed.

<a id="run"></a>

## 🟩 Run 💝

[Review decisions](docs/06_00_review_cohort.md#review-options) · [Phase encoding](docs/06_00_review_cohort.md#phase-encoding-review) · [Clinical eligibility](docs/06_05_audit_eligibility.md)

Run the block in one shell. It stops after the first preview. Run the commented commands individually at the indicated stages. **Finalization cannot be undone.**

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step07_quality-control"
PREVIOUS_STEP="Step06_archive-merge"
INPUT_DIR="$ADNI_WORK_DIR/$PREVIOUS_STEP/cohort"
# For a single study, use its Step 5 folder instead
# INPUT_DIR="$ADNI_WORK_DIR/Step05_postprocessing-XCP-D"

review_cohort() {
  "$REPO/RS-fMRI+T1/.venv/bin/python" \
    "$REPO/RS-fMRI+T1/🔴07-quality-control/code/06_00_review_cohort.py" \
    "$ADNI_WORK_DIR" --input-dir "$INPUT_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME" "$@"
}

# Compute MRIQC flags once and preview the full cohort
review_cohort iqms && review_cohort preview

# Review files are in $ADNI_WORK_DIR/$STEP_NAME/postprocessing/<config-id>/
# Read review-preview.tsv, edit visual_review.tsv and repeat after each edit
# review_cohort preview

# Check that no reviews are pending before finalizing
# review_cohort finalize --cohort-complete

# Check final_qc_master.tsv for at least one final_qc_status=include
# review_cohort clinical

# To use external MRIQC flags, skip iqms and use the same file for both commands
# review_cohort preview --mriqc-flags "$ADNI_WORK_DIR/shared-review/mriqc-flags.tsv"
# review_cohort finalize --cohort-complete --mriqc-flags "$ADNI_WORK_DIR/shared-review/mriqc-flags.tsv"

# To leave unresolved runs out of clinical review
# review_cohort finalize --cohort-complete --allow-pending

# Add only the clinical options you need to one clinical command
# review_cohort clinical --final-qc "$ADNI_WORK_DIR/shared-review/final_qc_master.tsv"
# review_cohort clinical --tables "$ADNI_WORK_DIR/shared-clindata"
# review_cohort clinical --st-absence "$ADNI_WORK_DIR/shared-review/confirmed-st-absence.csv"
# review_cohort clinical --source-qc "$ADNI_WORK_DIR/shared-review/source-qc"
# review_cohort clinical --scan-links "$ADNI_WORK_DIR/shared-review/clinical_scan_links.tsv"
# review_cohort clinical --conversion-failures "$ADNI_WORK_DIR/shared-review/conversion-failures.csv"
# review_cohort --help
```

- `REPO` — Repository path.
- `ADNI_WORK_DIR` — Batch parent for a merged cohort or study folder for a single batch.
- `PREVIOUS_STEP` — Folder name used for `STEP_NAME` in Step 6.
- `INPUT_DIR` / `--input-dir` — Step 6 cohort or the single study’s Step 5 folder.
- `STEP_NAME` / `--step-dir` — Step 7 output folder. Keep it the same for all four commands.

**Run in order**

1. `iqms` — Compute cohort MRIQC flags.
2. `preview` — Read `review-preview.tsv`, update `visual_review.tsv` in the same folder and repeat until no reviews remain pending.
3. `finalize` — Save the final imaging decisions and close the review permanently.
4. `clinical` — Check eligibility if the master linked by `finalization.json` contains at least one `final_qc_status=include` row.

**Review options**

- `--mriqc-flags` — Use the same reviewed MRIQC flag table for `preview` and `finalize` in place of local `iqms` results.
- `--cohort-complete` — Required for `finalize` to confirm review of the full cohort.
- `--allow-pending` — Finalize while keeping unresolved runs out of clinical review.
- `--final-qc` — Select a cohort-finalized `final_qc_master.tsv` for clinical review.
- `--tables` — Select the folder containing `DXSUM.csv` and `PTDEMOG.csv`.
- `--st-absence` — Supply the reviewed CSV of confirmed slice-timing absences.
- `--source-qc` — Supply a verified source QC directory.
- `--scan-links` — Supply audited scan links with age at acquisition.
- `--conversion-failures` — Supply reviewed conversion exclusions as a CSV.
- `--help` — Show command usage and exit.

<a id="output"></a>

## 🟩 Output

Match EPI Image IDs to [`Step07_quality-control/inclusion/inclusion_audit.tsv`](docs/06_05_audit_eligibility.md). Keep only included runs with `INCLUSION_STATUS=eligible`. The metadata audit leaves `ANALYSIS_READY=False`.

## 🟩 Next

[Step 8](../🔴08-export/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
