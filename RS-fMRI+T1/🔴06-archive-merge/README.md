# 🟥 Step 6 · Archive and merge batches

## 🟩 Purpose

Archive each participant and merge batches for cohort QC or fresh preprocessing.

## 🟩 Input

Use completed Step 5 studies for packing, full archive sets for cohort QC or individual participant ZIPs for reprocessing.

<a id="run"></a>

## 🟩 Run 💝

[Run options](docs/06_00_archive.md#run-options) · [Pack and verify](docs/06_00_archive.md#pack-one-study-per-batch) · [Merge for cohort QC](docs/06_00_archive.md#merge-into-a-fresh-cohort) · [Reprocess participant ZIPs](docs/06_00_archive.md#reprocess-from-participant-zips)

List the completed batches in the loop. For a new cohort, uncomment the pack command with `--output`, the batch verification command and one merge command. **The ZIPs contain identifiable data and are unencrypted.**

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step06_archive-merge"
PREVIOUS_STEP="Step05_postprocessing-XCP-D"
ARCHIVE_ROOT="$ADNI_WORK_DIR/$STEP_NAME/archives"
PYTHON="$REPO/RS-fMRI+T1/.venv/bin/python"
ARCHIVE="$REPO/RS-fMRI+T1/🔴06-archive-merge/code/06_00_archive.py"

(
  pack_batch() {
    RECEIPT="$BATCH_DIR/$PREVIOUS_STEP/processed-pairs.json"
    test -f "$RECEIPT" || { printf 'Missing Step 5 record: %s\n' "$RECEIPT" >&2; return 1; }

    "$PYTHON" "$ARCHIVE" pack "$BATCH_DIR" "$@"
  }

  set --
  for BATCH_NAME in "Batch_001" "Batch_002"; do
    BATCH_DIR="$ADNI_WORK_DIR/$BATCH_NAME"
    ARCHIVE_DIR="$ARCHIVE_ROOT/$BATCH_NAME"

    # Pack each batch
    (
      set --
      # set -- "$@" --original "$BATCH_DIR/Step02_dicom-to-nifti"
      # set -- "$@" --bids "$BATCH_DIR/Step03_BIDS"
      # set -- "$@" --include-work

      # Choose preview or packing
      # pack_batch --dry-run "$@"
      # pack_batch --output "$ARCHIVE_DIR" "$@"
    ) || exit 1

    # Verify each archive before merging
    # "$PYTHON" "$ARCHIVE" verify "$ARCHIVE_DIR" || exit 1
    set -- "$@" "$ARCHIVE_DIR"
  done

  # Choose one cohort destination
  # "$PYTHON" "$ARCHIVE" merge "$@" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"
  # "$PYTHON" "$ARCHIVE" merge "$@" --output "$ADNI_WORK_DIR/Cohort"
)

# Verify or restore selected participant ZIPs separately
# "$PYTHON" "$ARCHIVE" verify "$ARCHIVE_ROOT/Batch_001/999_S_0001.zip"
# "$PYTHON" "$ARCHIVE" merge "$ARCHIVE_ROOT/Batch_001/999_S_0001.zip" "$ARCHIVE_ROOT/Batch_002/999_S_0002.zip" \
#   --reprocess --output "$ADNI_WORK_DIR/Reprocess"

# Command help
# "$PYTHON" "$ARCHIVE" pack --help
# "$PYTHON" "$ARCHIVE" verify --help
# "$PYTHON" "$ARCHIVE" merge --help
```

<a id="output"></a>

## 🟩 Output

- Each [archive set](docs/06_00_archive.md#batch-records) in `Step06_archive-merge/archives/<batch>/` contains participant ZIPs, `cohort_metadata.zip`, `batch_metadata.json`, `archive-index.json` and `processing_master.xlsx`.
- The merged cohort in `Step06_archive-merge/cohort/` has one `bids/sub-<id>/sub-<id>_mapping.json` per participant, the combined results and `shared-metadata/archive-merge.json`. Find Step 4B image records by BOLD Image ID in `03-imaging/images/`.
- `Reprocess/bids/` contains the selected sessions, participant mappings and verification records for a new run.

## 🟩 Next

[Step 7](../🔴07-quality-control/README.md) · [Step 4A](../🔴04-preprocessing-fMRIPrep/a-preparation/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
