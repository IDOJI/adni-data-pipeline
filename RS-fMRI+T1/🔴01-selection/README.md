# 🟥 Step 1 · Select resting-state fMRI and T1w scans

## 🟩 Purpose

Match each eligible resting-state fMRI scan (BOLD EPI) to one T1w scan and list the Image IDs to download.

## 🟩 Input

Under `$ADNI_WORK_DIR`, save the [IDA exports](docs/01_01_request_adni_access.md#export-the-collections) and [quality tables](docs/01_02_check_source_quality.md).

- `01-collections/` — `EPI.csv` lists resting-state BOLD scans acquired with echo-planar imaging (EPI). `T1.csv` lists T1-weighted structural scans (T1w).
- `shared-clindata/` — `MRIQC.csv`, `NFQ.csv` and the relevant Mayo grades (`MAYO_GO2.csv` for GO/2, `MAYO_ADNI3.csv` for ADNI3).

[![IDA collections and ADNI quality tables determine which BOLD–T1w pairs enter the download list.](../../.github/diagrams/01_selection.png)](../../.github/diagrams/01_selection.png)

<a id="run"></a>

## 🟩 Run 💝

- `REPO` — The full path to the `adni-data-pipeline/` repository from Step 0.
- `ADNI_WORK_DIR` — The full path to the private study folder from Step 0. It contains `01-collections/` and `shared-clindata/`.
- `STEP_NAME` — The folder name for the scan selection records and download list. The default is `Step01_selection`.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step01_selection"

"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴01-selection/code/01_00_select_scans.py" \
  "$ADNI_WORK_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"
```

<a id="output"></a>

## 🟩 Output

[Check both Image IDs and dates](docs/01_00_select_scans.md) in `shared-metadata/bids_session_mapping.tsv`. Review held pairs, including ADNI4, in `Step01_selection/images/05.pairing-review.csv`.

Download the IDs in `Step01_selection/images/09.download-candidates.txt` from IDA. Extract the DICOMs under `02-sourcedata/` with their original names.

```text
02-sourcedata/
├── batch-a/ADNI/123_S_4567/Resting_State/2020-01-01_12_00/I801449/
│   └── *.dcm
└── batch-b/ADNI/123_S_4567/MPRAGE/2020-01-04_12_31_36.0/I902451/
    └── *.dcm
```

## 🟩 Next

[Step 2](../🔴02-dicom-to-nifti/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/) · [Mermaid source](../../.github/diagrams/01_selection.mmd)
