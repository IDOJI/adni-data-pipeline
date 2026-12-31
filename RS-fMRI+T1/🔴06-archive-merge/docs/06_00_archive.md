# 🟥 Pack, verify and merge participants

Keep the source study until a restored ZIP has passed verification. The ZIPs contain identifiable data and are unencrypted. Use private storage and keep copies outside this repository.

[![Pack, verify and merge](../../../.github/diagrams/06_00_code_archive.png)](../../../.github/diagrams/06_00_code_archive.mmd)

<a id="run-options"></a>

## 🟩 Run options

The [Step 6 Run block](../README.md#run) defines `SOURCE_STUDY` for packing and `ADNI_WORK_DIR` for analysis. These folders can have unrelated names and locations. The optional Step 5 folder check uses `PREVIOUS_STEP`. Start with verification if you already have ZIPs.

| Command | Option | Effect |
|---|---|---|
| `pack` | `--dry-run` | List participants and current statuses without writing ZIPs. |
| `pack` | `--output` | Write one ZIP per participant to a new folder or add new names to a participant ZIP directory. |
| `pack` | `--subject` | Select one PTID, such as `--subject 999_S_0001`. Repeat for more people. The default packs everyone. |
| `pack` | `--original` | Identify the external Step 2 participant NIfTI folder. |
| `pack` | `--bids` | Choose the BIDS dataset used for processing when more than one is available. |
| `pack` | `--include-work` | Include local per-case work files. This can substantially increase archive size. |
| `pack` | `--include-clinical` | Include the participant's rows from the prepared clinical and slice timing review tables. |
| `merge` | `--step-dir` | Create `cohort/` under the Step 6 folder and register it for Steps 7–9. |
| `merge` | `--output` | Write a new standalone study. For cohort review use its path as `ADNI_WORK_DIR`. |
| `merge` | `--reprocess` | Restore the selected ZIPs' verified BIDS inputs to a fresh `--output` folder for Step 4A. |
| All | `--help` | Print the command's options. |

<a id="pack-one-study-per-batch"></a>

## 🟩 Pack one study

Use the variables from the Run block. Point `SOURCE_STUDY` at the study root. Step 6 checks the saved folder names, input scan identities, processing settings and completion records. Keep each Step 4B and Step 5 participant folder intact until its ZIP has been verified.

```sh
"$PYTHON" "$ARCHIVE" pack "$SOURCE_STUDY" --dry-run
"$PYTHON" "$ARCHIVE" pack "$SOURCE_STUDY" --output "$ARCHIVE_DIR"
"$PYTHON" "$ARCHIVE" verify "$ARCHIVE_DIR"
```

Repeat with another study to add new participants. To add one person from a larger study, include `--subject 999_S_9999` in the pack command. The command still checks the recorded source study. Packing stops if a destination PTID already exists. If one participant has more visits in another study, write the second ZIP to a different directory. Keep the original `<PTID>.zip` filename and pass both paths to `merge`. The source studies can even have the same folder name.

For an input-only backup, the command also accepts a verified Step 3 dataset, earlier studies and legacy runtimes with `inputs/raw/`, `sources/`, `runs/` and `results/`. Use `--original` for a custom Step 2 folder and `--bids` for an external BIDS dataset. A backup of unprocessed images cannot supply completed processing evidence.

For an input-only backup, pass a copied folder containing one or more `sub-*` directories or name one participant directly. Passing the original Step 3 dataset can also include matching Step 2 and processing outputs in its parent study. Keep each participant’s mapping and session files together. Include `subject.json` for older two-file outputs. The following example produces `999_S_0001.zip` without reading the parent study's processing results.

```sh
"$PYTHON" "$ARCHIVE" pack "$SOURCE_STUDY/Step03_BIDS/sub-999S0001" --output "$ARCHIVE_DIR"
"$PYTHON" "$ARCHIVE" verify "$ARCHIVE_DIR/999_S_0001.zip"
```

A participant ZIP (v3) omits the raw BIDS root `dataset_description.json`. New Step 3 mappings carry `dataset_description` and selection evidence inside `bids/sub-<id>/sub-<id>_mapping.json`. ZIPs from two-file inputs keep the separate evidence in `evidence/Step03/subject.json`. Earlier folders with only a mapping and its scans can be backed up and checked against that mapping. Without verified selection evidence, the ZIP supports storage and restore only. Keep the study root as the input when you want to include Step 4B and Step 5 results.

<a id="batch-records"></a>

## 🟩 Inside one participant ZIP

- `manifest.json` records the participant, mapped visits, processing settings, software versions, QC evidence, file sizes and SHA-256 hashes. The original `BatchID` in the scan mapping identifies a source. You can move or select a ZIP independently.
- `bids/` holds this participant's images, JSON files and mapping. Step 6 verifies the Step 3 participant record and uses its selection, age, source QC, phase encoding and slice timing evidence for the `step4a` entry. Older datasets without that evidence can use the original selection receipt.
- `original/<PTID>/` holds verified Step 2 files when available. If the recorded Step 2 folder is absent, a verified Step 3 dataset can produce a ZIP marked `bids_only`. An explicit `--original` must point to the matching files.
- `03-imaging/results/<PTID>/` holds the native per-pair results. `03-imaging/images/` contains [direct Step 3 decisions](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_00_preprocess.md#epi-correction), including skipped scans. `evidence/` holds the participant's stage records. Validated derivative files and referenced assets are restored from the ZIP.
- Identical file contents share a ZIP member. Restore using `merge` so every logical path is reconstructed as an independent file. Licenses, shared caches and DICOM downloads stay in the source environment.

<a id="clinical-records"></a>

## 🟩 Include clinical records for offline review

To run Step 7 without returning to the source tables, prepare `Step01_selection/1.clinical-data/DXSUM.csv`, `Step01_selection/1.clinical-data/PTDEMOG.csv` and the reviewed `Step01_selection/1.clinical-data/confirmed-st-absence.csv` in the study. Use this command in place of the default pack command.

```sh
"$PYTHON" "$ARCHIVE" pack "$SOURCE_STUDY" --include-clinical --output "$ARCHIVE_DIR"
```

Only rows for the matching PTID or unique RID and reviewed slice timing exclusions for its scans travel in each ZIP. Optional `DM.csv`, `ADSL.csv` and `APOERES.csv` are included when available. Protect these ZIPs as clinical records. Step 6 builds `archived-clinical/` only when all selected ZIPs carry clinical evidence. It restores optional tables common to all of them. Conflicting records for the same person require review.

Without this option, supply the clinical tables and reviewed absence file in the analysis workspace for [Step 7 clinical review](../../🔴07-quality-control/docs/06_00_review_cohort.md#clinical-inputs). If a study lacks the verified Step 1 evidence, supply reviewed `--scan-links` and `--source-qc` or repack the study with its selection records. A ZIP cannot supply a missing clinical or visual decision.

## 🟩 Verify before and after transfer

```sh
"$PYTHON" "$ARCHIVE" verify "$ARCHIVE_DIR/999_S_9999.zip"
"$PYTHON" "$ARCHIVE" verify "$ARCHIVE_DIR"
```

A directory check covers the ZIPs present. Compare participant and visit counts with your intended selection to catch missing transfers. Older indexed archives still need their original `archive-index.json`, `cohort_metadata.zip`, workbook and any recorded batch metadata for full review. Restore complete legacy sets together or repack the source study in the current format.

<a id="merge-into-a-fresh-cohort"></a>

## 🟩 Merge into a fresh cohort

To use every ZIP in the directory, run the following command in the analysis workspace.

```sh
"$PYTHON" "$ARCHIVE" merge "$ARCHIVE_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"
```

Alternatively, select files directly. This example combines visits from two copies of a participant's ZIP and adds a second participant.

```sh
"$PYTHON" "$ARCHIVE" merge "$ARCHIVE_DIR/999_S_9999.zip" "/private/other-visits/999_S_9999.zip" "$ARCHIVE_DIR/999_S_9998.zip" --output "$ADNI_WORK_DIR/Cohort"
```

Both merge modes create one new `bids/dataset_description.json` for the selected participants. If every participant has the required evidence, the description includes the SHA-256 of the newly generated `adni_verification.json`. Earlier v2 ZIPs retain their own description checks and can be combined with v3 ZIPs. Source-specific links and verification hashes never become the new dataset's metadata.

Step 6 preserves an unchanged integrated mapping byte for byte. When combining visits with verified selection evidence, it writes a new checksummed mapping. Older ZIPs with a separate participant description are restored into the same single-file format. The original records remain under `archive-records/<PTID>/source-…/`.

New ZIPs store processing evidence in `evidence/Step04B/<PTID>_preprocessing.json` and `evidence/Step05/<PTID>_postprocessing.json` when available. Verification also accepts the older `subject.json` in either location. After merging, check `archive-records/<PTID>/<PTID>_merge.json` for that participant’s visits and review status.

The merge uses the PTID and BOLD–T1w Image IDs. Different BOLD scans on the same date remain distinct. Matching visits appear once. Conflicting identities, hashes, processing settings or QC policies stop the merge. The combined `processing_master.xlsx` and `archive-merge.json` are created here. Look up a BOLD decision by Image ID in `03-imaging/images/I901234.json`.

Check `imaging_review` in the merge record. With `pending_review`, run [Step 7](../../🔴07-quality-control/README.md#run) on the combined cohort starting with `iqms`. Keep the analysis workspace for `--step-dir`, or switch to the new cohort folder for `--output`. Documented held or skipped visits do not become completed runs. A `storage_only` result lacks complete imaging evidence. Resume missing work in the original study or select fully processed ZIPs. Step 8 exports only eligible runs after final QC and clinical review.

<a id="reprocess-from-participant-zips"></a>

## 🟩 Reprocess from participant ZIPs

```sh
"$PYTHON" "$ARCHIVE" merge "$ARCHIVE_DIR/999_S_9999.zip" --reprocess --output "$ADNI_WORK_DIR/Reprocess"
```

Supply individual ZIP paths with verified `step4a` records. Step 6 rebuilds `bids/adni_verification.json`, mappings, sidecars and images in the new study. Set `ADNI_WORK_DIR` to that study and `PREVIOUS_STEP="bids"` for [Step 4A](../../🔴04-preprocessing-fMRIPrep/a-preparation/README.md#run). Processing results stay in the original ZIPs.
