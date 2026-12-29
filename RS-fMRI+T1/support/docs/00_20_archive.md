# 🟥 Pack, verify and merge participants

Use this optional utility after a batch finishes. Keep all visits of a participant in one study. The utility reads the original study in place and writes into a new directory. Keep the originals until you have verified the archive and checked the restored data. ZIPs contain identifiable study data and are unencrypted.

## 🟩 Pack one study per machine

Run these commands from the repository root. Set the paths for each machine. A legacy batch with `inputs/raw/`, `sources/`, `runs/` and `results/` can also be the input. The dry run lists participants and recorded statuses without scanning the image payloads.

```sh
REPO="${REPO:-$PWD}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
ARCHIVE_DIR="${ARCHIVE_DIR:-$HOME/adni-archives/site-a}"
COHORT_DIR="${COHORT_DIR:-$HOME/adni-cohort}"
PYTHON="$REPO/RS-fMRI+T1/.venv/bin/python"
ARCHIVE="$REPO/RS-fMRI+T1/support/workflow/00_26_archive.py"

"$PYTHON" "$ARCHIVE" pack "$ADNI_WORK_DIR" --dry-run
"$PYTHON" "$ARCHIVE" pack "$ADNI_WORK_DIR" --output "$ARCHIVE_DIR"
```

The default inputs are `Step02/` and `Step03/` in the study folder. For custom names, pass the study folder so the archiver can read the recorded paths. You can also pass either step folder when both are present. Earlier studies can use `Step2_dcm to nifti/` and `Step3_bids/` or `nifti_from_dicom/` and `bids/`. For external inputs append `--original "/path/to/participant-folders"` or `--bids "/path/to/bound-bids"` to both commands. Use `--include-work` only if you need temporary calculations. Keep licenses, the XCP-D TemplateFlow cache, DICOM collections and clinical source tables separately.

<a id="batch-records"></a>

## 🟩 Keep one archive set per batch

- **One ZIP per participant** contains the available Step 2 originals under `original/<PTID>/`, BIDS sessions under `bids/sub-…/`, Step 4A corrections and results. Its `manifest.json` lists paths, sizes and SHA-256 hashes. Identical files share one ZIP member. The merge command restores independent copies.
- **One `cohort_metadata.zip` per batch** keeps the path mappings under `evidence/metadata/` and the Step 3 records under `evidence/bids/sourcedata/conversion/`. The audit TSV lists Image IDs and conversion status, the hashes CSV checks file contents, `conversion.json` identifies the conversion and `original-json/` preserves one original sidecar per Image ID.
- **Keep `archive-index.json` and `processing_master.xlsx`** with all ZIPs. The index verifies the set. The workbook includes held and failed participants.

No extra session JSON is needed. The local `metadata/current.json` points to the active files on the processing machine. Resume unfinished work in the original study.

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

The command rechecks every package before publication. Conflicting IDs, duplicate participants, incompatible processing policies and conflicting shared paths stop the merge. Compare the restored `original/<PTID>/`, `bids/sub-…/` and `derivatives/` files with the source before deleting working files. Batch records are under `archive-records/`. Output directories must be new.

For complete current Image ID study sets, check for `pending_review` in `metadata/archive-merge.json`. Set `ADNI_WORK_DIR="$COHORT_DIR"` and repeat [Step 7](../../🔴07-quality-control/README.md#run) starting at `iqms`. The combined review uses the source execution evidence and phase check recorded at packing. Supply reviewed `--scan-links` and `--source-qc` for the full cohort at clinical review. Historical runtimes, incomplete sets and individual ZIP imports are marked `storage_only`. They do not receive new execution receipts. Step 8 still requires one compatible original XCP-D configuration and the full eligibility evidence.
