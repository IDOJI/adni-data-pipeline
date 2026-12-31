# 🟥 Pack, verify and merge participants

**ZIPs contain identifiable data and are unencrypted.** Keep them in private storage outside Git. Retain sources until verification.

[![Pack, verify and merge](../../../.github/diagrams/06_00_code_archive.png)](../../../.github/diagrams/06_00_code_archive.mmd)

<a id="run-options"></a>

## 🟩 Run options

In the [Run block](../README.md#run), uncomment the desired lines. Choose preview or packing, then verify before merging.

| Command | Option | Use |
|---|---|---|
| `pack` | `--dry-run` | Preview participants and statuses without writing ZIPs. |
| `pack` | `--output` | Write ZIPs outside the source study. Add new PTIDs only. |
| `pack` | `--subject 999_S_0001` | Select one PTID. Repeat for more. Default · all. |
| `pack` | `--original` | Specify the matching external Step 2 NIfTI root. |
| `pack` | `--bids` | Select the BIDS dataset used for processing. |
| `pack` | `--include-work` | Include per-case work trees. Expect larger ZIPs. |
| `pack` | `--include-clinical` | Include [prepared clinical and review rows](#clinical-records). |
| `verify` | ZIP or directory | Check integrity and identities for all supplied ZIPs. |
| `merge` | `--step-dir` | Register `cohort/` under Step 6 for Steps 7–9. |
| `merge` | `--output` | Create a standalone cohort. Use its path as `ADNI_WORK_DIR`. |
| `merge` | `--reprocess` | Restore verified inputs for Step 4A. Requires `--output`. |
| All | `--help` | Print command options. |

For `merge`, choose either `--step-dir` or `--output`. Verify each selected ZIP before merging.

<a id="pack-one-study-per-batch"></a>

## 🟩 Pack one study

Set `SOURCE_STUDY` to the study root for processing results. Step 6 checks paths, scan IDs, settings and completion records.

```sh
"$PYTHON" "$ARCHIVE" pack "$SOURCE_STUDY" --dry-run
"$PYTHON" "$ARCHIVE" pack "$SOURCE_STUDY" --output "$ARCHIVE_DIR"
"$PYTHON" "$ARCHIVE" verify "$ARCHIVE_DIR"
```

Repeat for each study. Existing PTIDs block packing. For additional visits, use another directory and merge both original `<PTID>.zip` paths. Legacy runtimes use `inputs/raw/`, `sources/`, `runs/` and `results/`.

**Input only** · Use a copy of the selected Step 3 folders or one `sub-*` folder. Keep scans, mapping and any legacy `subject.json` together. The original dataset path can also pick up parent-study results.

```sh
"$PYTHON" "$ARCHIVE" pack "$SOURCE_STUDY/Step03_BIDS/sub-999S0001" --output "$ARCHIVE_DIR"
"$PYTHON" "$ARCHIVE" verify "$ARCHIVE_DIR/999_S_0001.zip"
```

V3 ZIPs store the BIDS description and selection evidence in `bids/sub-<id>/sub-<id>_mapping.json`. Older two-file inputs keep `evidence/Step03/subject.json`. Without verified selection evidence, only storage and restore are available.

<a id="batch-records"></a>

## 🟩 Inside one participant ZIP

| Path | Contents |
|---|---|
| `manifest.json` | Participant, visits, settings, versions, QC, sizes and SHA-256 hashes. See `BatchID` in the mapping for source identity. |
| `bids/` | Images, sidecars and mapping. Selection, age, QC, phase encoding and slice timing support `step4a`. Older studies can use a selection receipt. |
| `original/<PTID>/` | Verified Step 2 files when available. Otherwise the archive can be `bids_only`. |
| `03-imaging/results/<PTID>/` | Per-pair results and referenced assets. |
| `03-imaging/images/` | [BOLD decisions](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_00_preprocess.md#epi-correction), including skips, by Image ID. |
| `evidence/Step04B/<PTID>_preprocessing.json` | Preprocessing evidence and software versions. |
| `evidence/Step05/<PTID>_postprocessing.json` | Postprocessing evidence and software versions. |

Older records may use `subject.json` and lack version details. Identical files share a ZIP member. Merge restores independent files. Licenses, shared caches and DICOM stay at the source.

<a id="clinical-records"></a>

## 🟩 Include clinical records for offline review

Prepare `DXSUM.csv`, `PTDEMOG.csv` and reviewed `confirmed-st-absence.csv` in `Step01_selection/1.clinical-data/`.

```sh
"$PYTHON" "$ARCHIVE" pack "$SOURCE_STUDY" --include-clinical --output "$ARCHIVE_DIR"
```

Each ZIP includes matching PTID or unique RID rows and reviewed slice timing exclusions. Optional tables · `DM.csv`, `ADSL.csv`, `APOERES.csv`.

Merge creates `archived-clinical/` only with evidence in every ZIP. It restores common optional tables. Review conflicts. Otherwise supply [Step 7 clinical inputs](../../🔴07-quality-control/docs/06_00_review_cohort.md#clinical-inputs) locally. Missing Step 1 evidence requires reviewed `--scan-links` and `--source-qc` or repacking with selection records.

## 🟩 Verify before and after transfer

```sh
"$PYTHON" "$ARCHIVE" verify "$ARCHIVE_DIR/999_S_9999.zip"
"$PYTHON" "$ARCHIVE" verify "$ARCHIVE_DIR"
```

Compare participant and visit counts with the intended selection. For legacy sets, keep `archive-index.json`, `cohort_metadata.zip`, workbook and batch metadata together.

<a id="merge-into-a-fresh-cohort"></a>

## 🟩 Merge into a fresh cohort

Register all verified ZIPs for Step 7.

```sh
"$PYTHON" "$ARCHIVE" merge "$ARCHIVE_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"
```

For a standalone cohort, select ZIPs directly. This example combines two visits and a second participant.

```sh
"$PYTHON" "$ARCHIVE" merge "$ARCHIVE_DIR/999_S_9999.zip" "/private/other-visits/999_S_9999.zip" "$ARCHIVE_DIR/999_S_9998.zip" --output "$ADNI_WORK_DIR/Cohort"
```

- **Identity** · Match PTID and BOLD–T1w Image IDs. Deduplicate matching visits. Keep distinct same-day scans. Conflicting identities, hashes, settings or QC policies stop the merge.
- **BIDS** · Both modes rebuild `bids/dataset_description.json`. Complete evidence adds the new `adni_verification.json` hash. V2 and v3 ZIPs can mix. Unchanged mappings retain their bytes. Combined verified visits get a new checksummed mapping.
- **Review** · Check `processing_master.xlsx` and `imaging_review` in `archive-merge.json`. Find visits in `archive-records/<PTID>/<PTID>_merge.json` and originals in `source-…/`.

| `imaging_review` | Next action |
|---|---|
| `pending_review` | Start [Step 7](../../🔴07-quality-control/README.md#run) with `iqms`. |
| `storage_only` | Resume missing work in the source study or select fully processed ZIPs. |

Held and skipped visits retain their status. Step 8 exports eligible runs after QC and clinical review.

<a id="reprocess-from-participant-zips"></a>

## 🟩 Reprocess from participant ZIPs

```sh
"$PYTHON" "$ARCHIVE" merge "$ARCHIVE_DIR/999_S_9999.zip" --reprocess --output "$ADNI_WORK_DIR/Reprocess"
```

Use individual ZIPs with verified `step4a` records. Set `ADNI_WORK_DIR` to the new study and `PREVIOUS_STEP="bids"` for [Step 4A](../../🔴04-preprocessing-fMRIPrep/a-preparation/README.md#run). Processing results stay in the ZIPs.
