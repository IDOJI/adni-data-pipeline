# 🟥 Step 6 · Archive and merge batches

## 🟩 Purpose

Archive each participant and merge batches for cohort QC or fresh preprocessing.

## 🟩 Input

Use completed Step 5 studies for packing, full archive sets for cohort QC or individual participant ZIPs for reprocessing.

<a id="run"></a>

## 🟩 Run 💝

- `REPO` — The full path to the `adni-data-pipeline/` repository from Step 0.
- `ADNI_WORK_DIR` — The full path to the common parent of the batch folders.
- `STEP_NAME` — The folder name for the archives and merged cohort. The default is `Step06_archive-merge`.
- `ARCHIVE_DIR` — The output path for one batch’s ZIP files and records. Replace `study` with the batch name in each packing command.
- `ARCHIVE_ROOT` — The parent folder of all batch archives. The merge commands read from this folder.

### 🟨 Pack each batch

Replace `/path/to/study` with the full path to the batch you want to pack. Store archives outside the batch folders. **The ZIPs contain identifiable data and are unencrypted.**

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step06_archive-merge"
ARCHIVE_DIR="$ADNI_WORK_DIR/$STEP_NAME/archives/study"

"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴06-archive-merge/code/06_00_archive.py" \
  pack "/path/to/study" --output "$ARCHIVE_DIR" &&
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴06-archive-merge/code/06_00_archive.py" \
  verify "$ARCHIVE_DIR"
```

### 🟨 Merge batches for cohort QC

Keep the same `STEP_NAME` and list all verified batches. The merge requires a new `cohort/` folder.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step06_archive-merge"
ARCHIVE_ROOT="$ADNI_WORK_DIR/$STEP_NAME/archives"

"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴06-archive-merge/code/06_00_archive.py" \
  merge "$ARCHIVE_ROOT/study" "$ARCHIVE_ROOT/another-study" \
  --step-dir "$ADNI_WORK_DIR/$STEP_NAME"
```

### 🟨 Reprocess selected participants

List the participant ZIPs from any batches and choose a new study folder. Each ZIP needs the [Step 4A evidence](docs/06_00_archive.md#reprocess-from-participant-zips) in its manifest.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step06_archive-merge"
ARCHIVE_ROOT="$ADNI_WORK_DIR/$STEP_NAME/archives"

"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴06-archive-merge/code/06_00_archive.py" \
  merge "$ARCHIVE_ROOT/study/999_S_0001.zip" "$ARCHIVE_ROOT/another-study/999_S_0002.zip" \
  --reprocess --output "$ADNI_WORK_DIR/Reprocess"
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
