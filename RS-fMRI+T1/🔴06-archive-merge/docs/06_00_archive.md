# 🟥 Pack, verify and merge participants

Use this stage after processing each batch. A single study can skip it and proceed directly to Step 7. The utility reads the original study in place and writes into a new directory. Keep the originals until you have verified the archive and checked the restored data. ZIPs contain identifiable study data and are unencrypted.

[![Pack, verify and merge](../../../.github/diagrams/06_00_code_archive.png)](../../../.github/diagrams/06_00_code_archive.mmd)

The [default Run commands](../README.md#run) keep `archives/` and `cohort/` together in `Step06/`. The merge option `--step-dir` records that choice for Steps 7–9. For the standalone `--output` examples below, use the resulting cohort directory itself as `ADNI_WORK_DIR` after merging.

## 🟩 Pack one study per batch

Run these commands from the repository root. Use distinct batch names, even when processing on different computers. If the study folders have the same name, assign distinct `--batch-id` values in Step 3 and separate archive directories. A legacy batch with `inputs/raw/`, `sources/`, `runs/` and `results/` can also be the input. The dry run lists participants and recorded statuses without scanning the image payloads.

```sh
REPO="${REPO:-$PWD}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
ARCHIVE_DIR="${ARCHIVE_DIR:-$HOME/adni-archives/site-a}"
COHORT_DIR="${COHORT_DIR:-$HOME/adni-cohort}"
PYTHON="$REPO/RS-fMRI+T1/.venv/bin/python"
ARCHIVE="$REPO/RS-fMRI+T1/🔴06-archive-merge/code/06_00_archive.py"

"$PYTHON" "$ARCHIVE" pack "$ADNI_WORK_DIR" --dry-run
"$PYTHON" "$ARCHIVE" pack "$ADNI_WORK_DIR" --output "$ARCHIVE_DIR"
```

Pass the study folder to pack the BIDS dataset and the exact Step 2 inputs recorded in its `sourcedata/conversion/conversion.json`. For a custom Step 2 folder before BIDS conversion, pass its path with `--original`. You can also pass either step folder when both are present. Earlier studies can use `Step2_dcm to nifti/` and `Step3_bids/` or `nifti_from_dicom/` and `bids/`. For external inputs append `--original "/path/to/participant-folders"` or `--bids "/path/to/bound-bids"` to both commands. Temporary work directories are omitted by default. The optional `--include-work` requires local files and links that resolve inside the study. Keep licenses, the XCP-D TemplateFlow cache, DICOM collections and clinical source tables separately.

<a id="batch-records"></a>

## 🟩 Keep one archive set per batch

- **One ZIP per participant** contains the available Step 2 originals under `original/<PTID>/`, BIDS sessions under `bids/sub-…/`, its individual mapping at `bids/sourcedata/sub-<id>.json`, `metadata/batch_metadata.json`, Step 4A corrections and results. Its `manifest.json` lists paths, sizes and SHA-256 hashes. Identical files share one ZIP member. The merge command restores independent copies.
- **One `cohort_metadata.zip` per batch** keeps batch configuration, QC evidence and the Step 3 records under `evidence/bids/sourcedata/conversion/`. The audit TSV lists Image IDs and conversion status, the hashes CSV checks file contents and `conversion.json` records the Step 2 input folder. Each participant ZIP holds that participant's original JSON files.
- **Keep `archive-index.json`, `batch_metadata.json` and `processing_master.xlsx`** with all ZIPs. The index verifies the set. The batch record stores software versions, processing settings, seeds, atlases and dates when available. The workbook includes held and failed participants.

The participant mapping records sessions, IDs, relative original and BIDS stems, hashes and BatchID. The local `metadata/current.json` points to the active files on the processing machine. Resume unfinished work in the original study.

## 🟩 Verify before and after transfer

```sh
"$PYTHON" "$ARCHIVE" verify "$ARCHIVE_DIR"
```

To inspect a single package use `verify "$ARCHIVE_DIR/999_S_9999.zip"` with its actual filename. Whole-directory verification additionally checks the inventory, workbook and archive hashes. Keep a trusted copy of the index for integrity checks.

## 🟩 Merge into a fresh cohort

Choose one command. For a single archive set use

```sh
"$PYTHON" "$ARCHIVE" merge "$ARCHIVE_DIR" --output "$COHORT_DIR"
```

For two independent machines use

```sh
"$PYTHON" "$ARCHIVE" merge "$ARCHIVE_DIR" "$HOME/adni-archives/site-b" --output "$COHORT_DIR"
```

The command rechecks the complete set before writing the cohort. It combines sessions by participant and the EPI–T1w Image ID pair. Different EPI scans on the same date remain distinct. Identical visits appear once, with both batch records retained. A conflicting pairing, file hash, processing policy or shared path stops the merge.

Compare the restored `original/<PTID>/`, `bids/sub-…/` and `derivatives/` files with the source before deleting working files. Batch records are under `archive-records/`. Output directories must be new.

For complete current Image ID study sets, check for `pending_review` in `metadata/archive-merge.json`. Set `ADNI_WORK_DIR="$COHORT_DIR"` and run [Step 7](../../🔴07-quality-control/README.md#run) starting at `iqms`. The combined review uses the source execution evidence and phase check recorded at packing. New archive sets carry merged age and source QC evidence; older archives require reviewed `--scan-links` and `--source-qc` as needed. Place private `DXSUM.csv`, `PTDEMOG.csv` and reviewed slice-timing absence evidence in the merged study root before clinical review. Historical runtimes, incomplete sets and individual ZIP imports are marked `storage_only`. They do not receive new execution receipts. Step 8 exports only runs with final imaging inclusion and clinical eligibility.
