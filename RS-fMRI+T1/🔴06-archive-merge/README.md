# 🟥 Step 6 · Pack and merge participant ZIPs

## 🟩 Purpose

Back up each participant in one ZIP and combine selected ZIPs for cohort review.

## 🟩 Input

- **Processed backup** · Study with Step 3, 4B and 5 participant folders.
- **Input only** · Copied Step 3 folders or one `sub-*` folder with scans and mapping. Keep any legacy `subject.json`.
- **Merge** · Individual `<PTID>.zip` files or a directory of ZIPs.

<a id="run"></a>

## 🟩 Run 💝

- [Run options](docs/06_00_archive.md#run-options)
- [Pack](docs/06_00_archive.md#pack-one-study-per-batch)
- [Merge for QC](docs/06_00_archive.md#merge-into-a-fresh-cohort)
- [Reprocess](docs/06_00_archive.md#reprocess-from-participant-zips)

Set `REPO`, `SOURCE_STUDY` and a separate analysis workspace (`ADNI_WORK_DIR`). Uncomment the commands you need. **ZIPs contain identifiable data and are unencrypted.**

Pack each study and verify before transfer. For existing ZIPs, start with verification. After verification, choose one merge command.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step06_archive-merge"
PREVIOUS_STEP="Step05_postprocessing-XCP-D"
SOURCE_STUDY="/path/to/processing-study"
ARCHIVE_DIR="$ADNI_WORK_DIR/$STEP_NAME/archives"
PYTHON="$REPO/RS-fMRI+T1/.venv/bin/python"
ARCHIVE="$REPO/RS-fMRI+T1/🔴06-archive-merge/code/06_00_archive.py"

(
  export PYTHON ARCHIVE ADNI_WORK_DIR STEP_NAME SOURCE_STUDY PREVIOUS_STEP ARCHIVE_DIR
  /bin/sh <<'ADNI_STEP6'
  pack_study() {
    # Optional check when you expect results from the default Step 5 folder
    # test -d "$SOURCE_STUDY/$PREVIOUS_STEP" || { printf 'Check the Step 5 folder\n' >&2; return 1; }
    "$PYTHON" "$ARCHIVE" pack "$SOURCE_STUDY" "$@"
  }

  # Choose preview or pack
  set --
  # set -- "$@" --subject 999_S_0001
  # set -- "$@" --original "$SOURCE_STUDY/Step02_dicom-to-nifti"
  # set -- "$@" --bids "$SOURCE_STUDY/Step03_BIDS"
  # set -- "$@" --include-work
  # set -- "$@" --include-clinical
  # pack_study --dry-run "$@" || exit 1
  # pack_study --output "$ARCHIVE_DIR" "$@" || exit 1

  # Verify before any merge
  # "$PYTHON" "$ARCHIVE" verify "$ARCHIVE_DIR" || exit 1
  # "$PYTHON" "$ARCHIVE" merge "$ARCHIVE_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"

  # Alternatively, merge selected ZIPs into a standalone cohort
  # "$PYTHON" "$ARCHIVE" merge "$ARCHIVE_DIR/999_S_0001.zip" "$ARCHIVE_DIR/999_S_0002.zip" --output "$ADNI_WORK_DIR/Cohort"

  # Optional fresh preprocessing
  # "$PYTHON" "$ARCHIVE" merge "$ARCHIVE_DIR/999_S_0001.zip" --reprocess --output "$ADNI_WORK_DIR/Reprocess"

  # "$PYTHON" "$ARCHIVE" pack --help
  # "$PYTHON" "$ARCHIVE" verify --help
  # "$PYTHON" "$ARCHIVE" merge --help
ADNI_STEP6
)
```

Wait for the success summary. Progress counts completed ZIPs. Verification writes no output folder.

<a id="output"></a>

## 🟩 Output

### 🟨 Folder Tree

```text
$ADNI_WORK_DIR/
└── Step06_archive-merge/
    ├── archives/                            # pack
    │   ├── 999_S_0001.zip
    │   └── 999_S_0002.zip
    └── cohort/                              # merge --step-dir
        ├── bids/
        │   ├── dataset_description.json     # Generated at merge
        │   ├── adni_verification.json       # With complete Step 4A evidence
        │   └── sub-999S0001/
        │       ├── sub-999S0001_mapping.json
        │       └── ses-<pair>/{anat,func}/
        ├── 03-imaging/
        ├── archive-records/<PTID>/
        │   ├── <PTID>_merge.json
        │   └── source-0001/               # Original records and software evidence
        ├── archived-clinical/               # If every ZIP includes clinical records
        ├── bids_session_mapping.tsv
        ├── processing_master.xlsx
        └── archive-merge.json
```

- **Pack** · Check [ZIP counts and records](docs/06_00_archive.md#batch-records) against your selection. Keep sources until verified.
- **Merge** · Check `imaging_review` in `archive-merge.json`. Use `<PTID>_merge.json` for individual visits.
- **Reprocess** · Use `Reprocess/bids/` for Step 4A.

## 🟩 Next

[Step 7](../🔴07-quality-control/README.md) · [Step 4A](../🔴04-preprocessing-fMRIPrep/a-preparation/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
