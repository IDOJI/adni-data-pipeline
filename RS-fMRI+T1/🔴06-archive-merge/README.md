# 🟥 Step 6 · Pack and merge participant ZIPs

## 🟩 Purpose

Back up each participant in one ZIP and combine selected ZIPs for cohort review.

## 🟩 Input

- For a processed backup, set `SOURCE_STUDY` to the study containing the Step 3, Step 4B and Step 5 participant folders. Keep the files until you have verified the ZIPs.
- For an input-only backup, use a copy of the desired Step 3 participant folders or a single `sub-*` folder containing the mapping and scans. The mapping carries the BIDS description and available selection evidence. Keep `subject.json` alongside older mappings that use it. Packing and verifying do not require the Step 3 root `dataset_description.json`.
- To merge, use individual `<PTID>.zip` files or a directory containing them. A new analysis workspace can be on a different computer.

<a id="run"></a>

## 🟩 Run 💝

[Run options](docs/06_00_archive.md#run-options) · [Pack](docs/06_00_archive.md#pack-one-study-per-batch) · [Merge for QC](docs/06_00_archive.md#merge-into-a-fresh-cohort) · [Reprocess](docs/06_00_archive.md#reprocess-from-participant-zips)

Set `ADNI_WORK_DIR` to the separate analysis workspace. For each completed study, set `SOURCE_STUDY` and uncomment the pack and verify lines. When all desired ZIPs are present, run verify and one merge command. **ZIPs contain identifiable data and are unencrypted.** Use `--include-clinical` only to include [prepared, participant-specific clinical records](docs/06_00_archive.md#clinical-records).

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

  # Choose a preview or pack the study or participant folder
  set --
  # set -- "$@" --subject 999_S_0001
  # set -- "$@" --original "$SOURCE_STUDY/Step02_dicom-to-nifti"
  # set -- "$@" --bids "$SOURCE_STUDY/Step03_BIDS"
  # set -- "$@" --include-work
  # set -- "$@" --include-clinical
  # pack_study --dry-run "$@" || exit 1
  # pack_study --output "$ARCHIVE_DIR" "$@" || exit 1

  # For existing ZIPs, start here
  # "$PYTHON" "$ARCHIVE" verify "$ARCHIVE_DIR" || exit 1
  # "$PYTHON" "$ARCHIVE" merge "$ARCHIVE_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"

  # Alternatively, merge only selected participants into a new cohort
  # "$PYTHON" "$ARCHIVE" merge "$ARCHIVE_DIR/999_S_0001.zip" "$ARCHIVE_DIR/999_S_0002.zip" --output "$ADNI_WORK_DIR/Cohort"

  # Optional fresh preprocessing
  # "$PYTHON" "$ARCHIVE" merge "$ARCHIVE_DIR/999_S_0001.zip" --reprocess --output "$ADNI_WORK_DIR/Reprocess"

  # "$PYTHON" "$ARCHIVE" pack --help
  # "$PYTHON" "$ARCHIVE" verify --help
  # "$PYTHON" "$ARCHIVE" merge --help
ADNI_STEP6
)
```

### 🟨 Read live progress

In an interactive terminal with Rich, the cyan heading identifies Step 6. Each purple divider identifies a participant. Check the input and output paths before following the yellow timer. During a large transfer, the display shows the current file, its position and the bytes processed in the current pass. Hashing and writing the same file each start at zero.

The percentage counts finished ZIPs. After the last ZIP, watch for source checks during packing or BIDS reconstruction and review records during a cohort merge. Wait for the green success summary before using the results. Verification reads the ZIPs without creating an output directory.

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
        │   ├── .bidsignore
        │   ├── README
        │   └── sub-999S0001/
        │       ├── sub-999S0001_mapping.json
        │       └── ses-EPII200T1I100/
        │           ├── anat/
        │           │   ├── sub-999S0001_ses-EPII200T1I100_T1w.nii.gz
        │           │   └── sub-999S0001_ses-EPII200T1I100_T1w.json
        │           └── func/
        │               ├── sub-999S0001_ses-EPII200T1I100_task-rest_bold.nii.gz
        │               └── sub-999S0001_ses-EPII200T1I100_task-rest_bold.json
        ├── 03-imaging/
        ├── archive-records/<PTID>/
        │   ├── <PTID>_merge.json
        │   └── source-0001/
        │       ├── manifest.json
        │       └── bids/sub-999S0001/sub-999S0001_mapping.json
        ├── archived-clinical/               # If every ZIP includes clinical records
        ├── bids_session_mapping.tsv
        ├── processing_master.xlsx
        └── archive-merge.json
```

- `archives/` contains [one ZIP per PTID](docs/06_00_archive.md#batch-records). Compare the verified participant count with your intended selection. Existing names are protected.
- Find each participant's software records in `evidence/Step04B/<PTID>_preprocessing.json` and `evidence/Step05/<PTID>_postprocessing.json` inside the ZIP. A cohort merge preserves these files under the participant's source folder in `archive-records/`. Earlier records may lack version details.
- Both merge modes create one `bids/dataset_description.json` for the restored BIDS dataset. Source descriptions stay with the participant records.
- `cohort/` contains the merged BIDS data, results, `processing_master.xlsx` and `archive-merge.json`. Check for `pending_review` before Step 7.
- `Reprocess/bids/` holds the selected scans and evidence for a fresh run when you use the reprocessing option.

## 🟩 Next

[Step 7](../🔴07-quality-control/README.md) · [Step 4A](../🔴04-preprocessing-fMRIPrep/a-preparation/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
