# 🟥 Step 7 · Review scan quality and clinical eligibility

## 🟩 Purpose

Review imaging quality and clinical eligibility for each scan.

## 🟩 Input

- **Imaging** · [Step 6 cohort](../🔴06-archive-merge/README.md) with `imaging_review=pending_review` in `archive-merge.json`, or one Step 5 study. Check MRIQC, XCP-D, pair mappings, [phase encoding](docs/06_00_review_cohort.md#phase-encoding-review) and [R packages](../🔴00-installation/docs/step7_r_packages.md).
- **Clinical** · Scan ages, source QC, `DXSUM.csv`, `PTDEMOG.csv` and [confirmed slice timing absences](docs/06_00_review_cohort.md#slice-timing-evidence). Use [workspace or archived records](docs/06_00_review_cohort.md#clinical-inputs).

<a id="run"></a>

## 🟩 Run 💝

- [Run options](docs/06_00_review_cohort.md#run-options)
- [Review decisions](docs/06_00_review_cohort.md#review-options)
- [Phase encoding](docs/06_00_review_cohort.md#phase-encoding-review)
- [Clinical inputs](docs/06_00_review_cohort.md#clinical-inputs)
- [Clinical eligibility](docs/06_05_audit_eligibility.md)

Set `REPO` and `ADNI_WORK_DIR` to the repository and Step 6 workspace or original Step 5 study. Run the block once. After preview, run each review command separately in the same shell. **Finalization cannot be undone.**

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step07_quality-control"
PREVIOUS_STEP="Step06_archive-merge"
INPUT_DIR="$ADNI_WORK_DIR/$PREVIOUS_STEP/cohort"
# For direct review in the original study, use its Step 5 folder
# INPUT_DIR="$ADNI_WORK_DIR/Step05_postprocessing-XCP-D"

review_cohort() (
  # Input and output folders
  # set -- "$@" --input-dir "$INPUT_DIR"
  # set -- "$@" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"

  case "$1" in
    preview|finalize)
      # External MRIQC flags
      # set -- "$@" --mriqc-flags "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/mriqc-flags.tsv"
      ;;
    clinical)
      # Clinical inputs
      # set -- "$@" --final-qc "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/final_qc_master.tsv"
      # set -- "$@" --tables "$ADNI_WORK_DIR/Step01_selection/1.clinical-data"
      # set -- "$@" --st-absence "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/confirmed-st-absence.csv"
      # set -- "$@" --source-qc "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/source-qc"
      # set -- "$@" --scan-links "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/clinical_scan_links.tsv"
      # set -- "$@" --conversion-failures "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/conversion-failures.csv"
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

# After full review, choose one. Allow pending only to exclude unresolved runs.
# review_cohort finalize --cohort-complete
# review_cohort finalize --cohort-complete --allow-pending

# Check final_qc_master.tsv for at least one final_qc_status=include
# review_cohort clinical

# review_cohort --help
```

<a id="output"></a>

## 🟩 Output

### 🟨 Folder Tree

```text
$ADNI_WORK_DIR/
└── Step07_quality-control/
    ├── cross-date-pairs.tsv                 # Only for pairs with different dates
    ├── cohort-iqms/
    │   └── all_IQMs_with_QC_flags_clean.tsv
    ├── postprocessing/<config-id>/
    │   ├── visual_review.tsv
    │   ├── review-preview.tsv
    │   └── finalizations/<id>/final_qc_master.tsv
    ├── <PTID>/<PTID>_quality_control.json    # Participant review evidence
    ├── finalization.json
    ├── clinical/
    └── inclusion/inclusion_audit.tsv
```

- [Cross-date pairs](docs/06_00_review_cohort.md#cross-date-pairs) appear only when dates differ.
- Match EPI Image IDs in the [inclusion audit](docs/06_05_audit_eligibility.md). Keep imaging inclusions with `INCLUSION_STATUS=eligible`. Metadata review leaves `ANALYSIS_READY=False`.

## 🟩 Next

[Step 8](../🔴08-export/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
