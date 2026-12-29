# 🟥 Step 6 · Archive and merge batches

## 🟩 Purpose

Save each batch as verified participant ZIPs and combine the batches before cohort QC.

## 🟩 Input

Completed Step 5 studies in separate folders, for example `Batch_001/` and `Batch_002/`. A single study can go directly to [Step 7](../🔴07-quality-control/README.md).

<a id="run"></a>

## 🟩 Run

### 🟨 Pack each batch

Set `ADNI_WORK_DIR` to one study at a time. Run this block after each batch finishes.

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
ARCHIVE_ROOT="${ARCHIVE_ROOT:-$HOME/adni-archives}"
ARCHIVE_DIR="$ARCHIVE_ROOT/$(basename "$ADNI_WORK_DIR")"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴06-archive-merge/code/06_00_archive.py" pack "$ADNI_WORK_DIR" --output "$ARCHIVE_DIR" &&
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴06-archive-merge/code/06_00_archive.py" verify "$ARCHIVE_DIR"
```

### 🟨 Merge once

List all verified batch directories and choose a new cohort directory.

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ARCHIVE_ROOT="${ARCHIVE_ROOT:-$HOME/adni-archives}"
COHORT_DIR="${COHORT_DIR:-$HOME/adni-cohort}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴06-archive-merge/code/06_00_archive.py" merge \
  "$ARCHIVE_ROOT/Batch_001" "$ARCHIVE_ROOT/Batch_002" --output "$COHORT_DIR" &&
export ADNI_WORK_DIR="$COHORT_DIR"
```

<a id="output"></a>

## 🟩 Output

- Each [archive set](docs/06_00_archive.md#batch-records) contains participant ZIPs, `cohort_metadata.zip`, `batch_metadata.json`, `archive-index.json` and `processing_master.xlsx`.
- The merged cohort has one `bids/sourcedata/sub-<id>.json` per participant, the combined results and `metadata/archive-merge.json`.

## 🟩 Next

[Step 7](../🔴07-quality-control/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
