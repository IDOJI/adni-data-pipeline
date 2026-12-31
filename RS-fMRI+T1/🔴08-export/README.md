# 🟥 Step 8 · Export eligible scans and analysis results

## 🟩 Purpose

Export analysis tables or original BIDS images for eligible runs.

## 🟩 Input

- [Step 7 review](../🔴07-quality-control/README.md#output). Each exported run needs `final_qc_status=include` and `INCLUSION_STATUS=eligible`.
- XCP-D results and pair mappings from the Step 6 cohort or original Step 5 study.

<a id="run"></a>

## 🟩 Run 💝

- [Run options](docs/05_01_load_analysis_outputs.md#run-options)
- [Export formats](docs/05_01_load_analysis_outputs.md#choose-a-table-format)
- [Eligible BIDS images](docs/05_01_load_analysis_outputs.md#eligible-bids-images)
- [Check exported files](docs/05_01_load_analysis_outputs.md#find-a-successful-run)

Set `REPO` and reuse Step 7’s `ADNI_WORK_DIR`. Uncomment path options for custom folders. For TSV, run as shown. For another format, uncomment one line.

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

Check [analysis files](docs/05_01_load_analysis_outputs.md#find-a-successful-run) or [BIDS scan lists](docs/05_01_load_analysis_outputs.md#eligible-bids-images) against Step 7. Reruns verify existing exports.

## 🟩 Next

[Step 9](../🔴09-harmonization/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
