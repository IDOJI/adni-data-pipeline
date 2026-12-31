# 🟥 Step 8 · Export eligible scans and analysis results

## 🟩 Purpose

Export only the sessions that passed both imaging QC and clinical review.

## 🟩 Input

Use the same analysis workspace as Step 7. Step 8 reads the final imaging decisions and clinical inclusion audit from Step 7 and the XCP-D results and session mapping from the merged cohort. For direct review after Step 5, use the original study folder.

<a id="run"></a>

## 🟩 Run 💝

[Run options](docs/05_01_load_analysis_outputs.md#run-options) · [Export formats](docs/05_01_load_analysis_outputs.md#choose-a-table-format) · [Eligible BIDS images](docs/05_01_load_analysis_outputs.md#eligible-bids-images) · [Check exported files](docs/05_01_load_analysis_outputs.md#find-a-successful-run)

Set `REPO` and `ADNI_WORK_DIR`. The default export uses TSV. Uncomment the path options for custom folders and choose at most one format per run.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step08_export"
PREVIOUS_STEP="Step07_quality-control"

(
  set --

  # Input and output folders
  # set -- "$@" --review-dir "$ADNI_WORK_DIR/$PREVIOUS_STEP"
  # set -- "$@" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"

  # Export format
  # set -- "$@" --format tsv
  # set -- "$@" --format parquet
  # set -- "$@" --format rds
  # set -- "$@" --format bids

  # set -- "$@" --help

  "$REPO/RS-fMRI+T1/.venv/bin/python" \
    "$REPO/RS-fMRI+T1/🔴08-export/code/05_00_export.py" \
    "$ADNI_WORK_DIR" "$@"
)
```

<a id="output"></a>

## 🟩 Output

### 🟨 Folder Tree

```text
$ADNI_WORK_DIR/
└── Step08_export/
    ├── <PTID>/<PTID>_export.json          # Participant export evidence
    └── analysis/<config-id>/
        ├── tsv/                             # Default export
        │   └── 999_S_0001/EPII801449T1I902451/
        │       ├── scans.tsv
        │       └── <run_dir>/atlas-<atlas>/
        │           ├── roi_timeseries.tsv
        │           └── fc.tsv
        └── bids/                            # Separate --format bids export
            └── sub-999S0001/ses-EPII801449T1I902451/
                ├── anat/
                └── func/
```

Each run with `final_qc_status=include` and `INCLUSION_STATUS=eligible` has [analysis tables and FC matrices](docs/05_01_load_analysis_outputs.md) under `Step08_export/analysis/<config-id>/tsv/<PTID>/<pair>/`.

The [BIDS export](docs/05_01_load_analysis_outputs.md#eligible-bids-images) writes eligible image pairs to `Step08_export/analysis/<config-id>/bids/`.

## 🟩 Next

[Step 9](../🔴09-harmonization/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
