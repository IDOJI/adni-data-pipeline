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

For external inputs append `--original "/path/to/participant-folders"` or `--bids "/path/to/bound-bids"` to both commands. Use the same folders used for conversion and processing. The default inputs are `nifti_from_dicom/` and `bids/`. Use `--include-work` when temporary calculations are needed. Keep licenses, the XCP-D TemplateFlow cache, original DICOM collections and clinical source tables separately. The archive is for data transfer and review. Resume unfinished workers in their original study.

Each participant gets a ZIP named by PTID with a `manifest.json` covering file paths, sizes and SHA-256 hashes. The ZIP keeps original BIDS files and any Step 4A sidecar corrections separately. Repeated content within one ZIP is stored once. Use `merge` to reconstruct the original paths. Retain `cohort_metadata.zip`, `archive-index.json` and `processing_master.xlsx` with the participant ZIPs. The workbook includes held and failed participants. A successful transfer confers no research inclusion.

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

The command rechecks every package before publication. Conflicting IDs, duplicate participants, incompatible processing policies and conflicting shared paths stop the merge. Check `bids/participants.tsv`, `derivatives/`, `metadata/bids_session_mapping.tsv`, `processing_master.xlsx` and the source records under `archive-records/`. Output directories must be new.

For complete current Image ID study sets, check for `pending_review` in `metadata/archive-merge.json`. Set `ADNI_WORK_DIR="$COHORT_DIR"` and repeat [Step 7](../../🔴07-quality-control/README.md#run) starting at `iqms`. The combined review uses the source execution evidence and phase check recorded at packing. Supply reviewed `--scan-links` and `--source-qc` for the full cohort at clinical review. Historical runtimes, incomplete sets and individual ZIP imports are marked `storage_only`. They do not receive new execution receipts. Step 8 still requires one compatible original XCP-D configuration and the full eligibility evidence.
