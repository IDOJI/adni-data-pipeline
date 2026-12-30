# 🟥 Pack, verify and merge participants

Use this stage after processing each batch. A single study can skip it and proceed directly to Step 7. The utility reads the original study in place and writes into a new directory. Keep the originals until you have verified the archive and checked the restored data. ZIPs contain identifiable study data and are unencrypted.

[![Pack, verify and merge](../../../.github/diagrams/06_00_code_archive.png)](../../../.github/diagrams/06_00_code_archive.mmd)

<a id="run-options"></a>

## 🟩 Run options

In the [Step 6 Run block](../README.md#run), set `REPO` to the repository path and `ADNI_WORK_DIR` to the common parent of the batch studies. Set `PREVIOUS_STEP` to the Step 5 folder name and `STEP_NAME` to the Step 6 folder name. List the batch names in the loop. Before packing, `pack_batch` checks for `$BATCH_DIR/$PREVIOUS_STEP/processed-pairs.json`. If the Step 5 folder names differ, pack the studies separately.

Remove the leading `#` from the lines you need. For a new cohort, enable the `pack_batch` line with `--output`, the batch `verify` command and one `merge` command. The loop stops if packing or verification fails. To reuse existing archives, enable verification and merging. Run individual ZIP commands separately using the same path settings.

| Command | Option | Effect |
|---|---|---|
| `pack` | `--dry-run` | Preview participants and statuses without copying or hashing images. Use this line alone for a preview. |
| `pack` | `--output` | Write each batch to a new `ARCHIVE_DIR` under `ARCHIVE_ROOT`, outside the source study. |
| `pack` | `--original` | Specify the Step 2 participant NIfTI folder. |
| `pack` | `--bids` | Specify the Step 3 BIDS dataset used for preprocessing. |
| `pack` | `--include-work` | Include temporary per-case work directories. |
| `merge` | `--step-dir` | Create `cohort/` alongside `archives/` in the Step 6 folder and register it for Steps 7–9. |
| `merge` | `--output` | Write a standalone cohort to a new folder. Use that folder as `ADNI_WORK_DIR` for Step 7. |
| `merge` | `--reprocess` | Restore selected participant ZIPs for Step 4A. Enable both lines of the ZIP merge command and supply a new `--output` folder. |
| All three | `--help` | Show the selected command’s usage and exit. |

## 🟩 Pack one study per batch

Run these commands from the repository root. Use a distinct study folder name and archive directory for each batch, including batches processed on different computers. A legacy batch with `inputs/raw/`, `sources/`, `runs/` and `results/` can also be the input. The dry run lists participants and recorded statuses without scanning the image payloads.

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

Pass the study folder to pack the BIDS dataset and downstream results. A complete Step 3 dataset can be archived without Step 2. If the original folder is available locally, the archive also verifies and includes its files. For a custom Step 2 folder before BIDS conversion, pass its path with `--original`. You can also pass the verified Step 3 folder directly, or either step folder when both are present. Earlier studies can use `Step2_dcm to nifti/` and `Step3_bids/` or `nifti_from_dicom/` and `bids/`. For external inputs append `--original "/path/to/participant-folders"` or `--bids "/path/to/bound-bids"` to both commands. Temporary work directories are omitted by default. The optional `--include-work` requires local files and links that resolve inside the study. Keep licenses, the XCP-D TemplateFlow cache, DICOM collections and clinical source tables separately.

<a id="batch-records"></a>

## 🟩 Keep one archive set per batch

- **One ZIP per participant** contains the available Step 2 originals under `original/<PTID>/`, BIDS sessions under `bids/sub-…/`, its individual mapping at `bids/sub-<id>/sub-<id>_mapping.json`, `metadata/batch_metadata.json`, Step 4A corrections and results. Its `manifest.json` lists paths, sizes and SHA-256 hashes. Identical files share one ZIP member. The merge command restores independent copies.
- **One `cohort_metadata.zip` per batch** keeps batch configuration and QC evidence. Each participant ZIP holds the participant’s BIDS mapping and any available original JSON files.
- **Keep `archive-index.json`, `batch_metadata.json` and `processing_master.xlsx`** with all ZIPs. The index verifies the set. The batch record stores software versions, processing settings, seeds, atlases and dates when available. The workbook includes held and failed participants.

The participant mapping records sessions, IDs, relative original and BIDS stems, hashes and BatchID. Each participant ZIP also includes the [Step 4B decisions](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_00_preprocess.md#epi-correction) for its BOLD images under `03-imaging/images/`, including skipped images. Resume unfinished work in the original study.

## 🟩 Verify before and after transfer

```sh
"$PYTHON" "$ARCHIVE" verify "$ARCHIVE_DIR"
```

To inspect a single package use `verify "$ARCHIVE_DIR/999_S_9999.zip"` with its actual filename. Whole-directory verification additionally checks the inventory, workbook and archive hashes. Keep a trusted copy of the index for integrity checks.

<a id="reprocess-from-participant-zips"></a>

## 🟩 Reprocess from participant ZIPs

Use the [Step 6 command](../README.md#run) with `--reprocess` and a new `--output` folder. Pass each ZIP directly. The command checks the stored hashes and restores the BIDS images and JSON files. It combines visits by participant and EPI–T1w Image IDs, including visits from different batches.

The `step4a` entry in each `manifest.json` holds that participant’s selected scans, pairing decisions, scan ages and source QC rows. It includes the available phase encoding and slice timing evidence. The archive also preserves the original Step 2 files when available. If an older ZIP lacks the entry, pack the original study again with its verified selection records.

The new study contains `bids/` and the source records under `archive-records/`. Step 6 writes one dataset description, README and ignore list and rebuilds `adni_verification.json` from the selected participants. Set `ADNI_WORK_DIR` to the output folder and run [Step 4A](../../🔴04-preprocessing-fMRIPrep/a-preparation/README.md#run). The earlier processing results stay in their ZIPs.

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

Look up a BOLD image across batches by opening `03-imaging/images/I901234.json` in the merged cohort. The file retains its original batch ID and correction decision. The merge checks these files against the participant mapping and BOLD JSON and records their hashes in `shared-metadata/archive-merge.json`. A conflicting record for the same Image ID stops the merge.

For complete current Image ID study sets, check for `pending_review` in `shared-metadata/archive-merge.json`. For an explicit `--output` merge, set `ADNI_WORK_DIR="$COHORT_DIR"`. Run [Step 7](../../🔴07-quality-control/README.md#run) starting at `iqms`. The combined review uses the source execution evidence and phase check recorded at packing. New archive sets carry merged age and source QC evidence; older archives require reviewed `--scan-links` and `--source-qc` as needed. Before clinical review, put `DXSUM.csv` and `PTDEMOG.csv` in `$ADNI_WORK_DIR/shared-clindata/` and `confirmed-st-absence.csv` in `$ADNI_WORK_DIR/shared-review/`. Use the batch parent for a `--step-dir` merge or the merged folder for an explicit `--output`. Historical runtimes, incomplete sets and individual ZIP imports are marked `storage_only`. They do not receive new execution receipts. Step 8 exports only runs with final imaging inclusion and clinical eligibility.
