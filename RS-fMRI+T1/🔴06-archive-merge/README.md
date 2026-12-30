# 🟥 Step 6 · Archive and merge batches

## 🟩 Purpose

Save each batch as verified participant ZIPs and combine the batches before cohort QC.

## 🟩 Input

Completed Step 5 studies. Use a different `ADNI_WORK_DIR` for each batch during Steps 1–5. Each batch can be archived with its Step 3 dataset and downstream results even when the original acquisition folders are offline. A single study can go directly to [Step 7](../🔴07-quality-control/README.md).

<a id="run"></a>

## 🟩 Run

### 🟨 Pack each batch

Set `ADNI_WORK_DIR` to the common parent of the batches. Store archives outside the batch folders. **The ZIPs contain identifiable data and are unencrypted.**

```sh
# 1. Set the common parent directory
BASE_DIR="/path/to/parent"

# 2. Set the repository, study and output folder name
REPO="$BASE_DIR/adni-data-pipeline"
ADNI_WORK_DIR="$BASE_DIR/adni-work"
STEP_NAME="Step06"
ARCHIVE_DIR="$ADNI_WORK_DIR/$STEP_NAME/archives/study"

# 3. Pack and verify this batch
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴06-archive-merge/code/06_00_archive.py" \
  pack "/path/to/study" --output "$ARCHIVE_DIR" &&
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴06-archive-merge/code/06_00_archive.py" \
  verify "$ARCHIVE_DIR"
```

### 🟨 Merge once

Keep the same `STEP_NAME` and list all verified batches. The merge requires a new `cohort/` folder.

```sh
# 1. Set the common parent directory
BASE_DIR="/path/to/parent"

# 2. Set the repository, study and output folder name
REPO="$BASE_DIR/adni-data-pipeline"
ADNI_WORK_DIR="$BASE_DIR/adni-work"
STEP_NAME="Step06"
ARCHIVE_ROOT="$ADNI_WORK_DIR/$STEP_NAME/archives"

# 3. Combine the verified archives for cohort review
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴06-archive-merge/code/06_00_archive.py" \
  merge "$ARCHIVE_ROOT/study" "$ARCHIVE_ROOT/another-study" \
  --step-dir "$ADNI_WORK_DIR/$STEP_NAME"
```

<a id="output"></a>

## 🟩 Output

- Each [archive set](docs/06_00_archive.md#batch-records) in `Step06/archives/<batch>/` contains participant ZIPs, `cohort_metadata.zip`, `batch_metadata.json`, `archive-index.json` and `processing_master.xlsx`.
- The merged cohort in `Step06/cohort/` has one `bids/sub-<id>/sub-<id>_mapping.json` per participant, the combined results and `metadata/archive-merge.json`.

## 🟩 Next

[Step 7](../🔴07-quality-control/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
