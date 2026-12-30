# 🟥 Step 7 · Review scan quality and clinical eligibility

## 🟩 Purpose

Review imaging quality across the pooled cohort and assess clinical eligibility for included scans.

## 🟩 Input

- Imaging — MRIQC measures, XCP-D results, the pair mapping, [phase-encoding evidence](docs/06_00_review_cohort.md#phase-encoding-review) and [R packages](../🔴00-installation/docs/step7_r_packages.md).
- Clinical review — age and source QC evidence from the Step 4A records or the merged archives, `DXSUM.csv` and `PTDEMOG.csv` in `shared-clindata/`, and [`shared-review/confirmed-st-absence.csv`](docs/06_00_review_cohort.md#slice-timing-evidence). Keep the clinical tables and review file under `$ADNI_WORK_DIR`.

<a id="run"></a>

## 🟩 Run 💝

[Run options](docs/06_00_review_cohort.md#run-options) · [Review decisions](docs/06_00_review_cohort.md#review-options) · [Phase encoding](docs/06_00_review_cohort.md#phase-encoding-review) · [Clinical inputs](docs/06_00_review_cohort.md#clinical-inputs) · [Clinical eligibility](docs/06_05_audit_eligibility.md)

Set `REPO` and `ADNI_WORK_DIR`. Uncomment only the options you need. Run the block in one shell, then run each review command separately as you reach it. **Finalization cannot be undone.**

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step07_quality-control"
PREVIOUS_STEP="Step06_archive-merge"
INPUT_DIR="$ADNI_WORK_DIR/$PREVIOUS_STEP/cohort"
# For a single study, use its Step 5 folder instead
# INPUT_DIR="$ADNI_WORK_DIR/Step05_postprocessing-XCP-D"

review_cohort() (
  # Input and output folders
  # set -- "$@" --input-dir "$INPUT_DIR"
  # set -- "$@" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"

  case "$1" in
    preview|finalize)
      # External MRIQC flags
      # set -- "$@" --mriqc-flags "$ADNI_WORK_DIR/shared-review/mriqc-flags.tsv"
      ;;
    clinical)
      # Clinical inputs
      # set -- "$@" --final-qc "$ADNI_WORK_DIR/shared-review/final_qc_master.tsv"
      # set -- "$@" --tables "$ADNI_WORK_DIR/shared-clindata"
      # set -- "$@" --st-absence "$ADNI_WORK_DIR/shared-review/confirmed-st-absence.csv"
      # set -- "$@" --source-qc "$ADNI_WORK_DIR/shared-review/source-qc"
      # set -- "$@" --scan-links "$ADNI_WORK_DIR/shared-review/clinical_scan_links.tsv"
      # set -- "$@" --conversion-failures "$ADNI_WORK_DIR/shared-review/conversion-failures.csv"
      ;;
  esac

  "$REPO/RS-fMRI+T1/.venv/bin/python" \
    "$REPO/RS-fMRI+T1/🔴07-quality-control/code/06_00_review_cohort.py" \
    "$ADNI_WORK_DIR" "$@"
)

# First review with local MRIQC flags
review_cohort iqms && review_cohort preview

# Edit visual_review.tsv and repeat the preview after each edit
# review_cohort preview

# After reviewing the full cohort, choose one finalization command
# review_cohort finalize --cohort-complete
# review_cohort finalize --cohort-complete --allow-pending

# Check final_qc_master.tsv for at least one final_qc_status=include
# review_cohort clinical

# review_cohort --help
```

<a id="output"></a>

## 🟩 Output

Open [`Step07_quality-control/cross-date-pairs.tsv`](docs/06_00_review_cohort.md#cross-date-pairs) for all pairs with different acquisition dates. A negative `interval_days` means the T1w came first. A positive value means it came later. If every pair was acquired on the same day, the terminal reports zero and no file is created. Date differences alone do not exclude scans.

Match EPI Image IDs to [`Step07_quality-control/inclusion/inclusion_audit.tsv`](docs/06_05_audit_eligibility.md). Keep only included runs with `INCLUSION_STATUS=eligible`. The metadata audit leaves `ANALYSIS_READY=False`.

## 🟩 Next

[Step 8](../🔴08-export/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
