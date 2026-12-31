# 🟥 Step 1 · Select resting-state fMRI and T1w scans

## 🟩 Purpose

Match each eligible resting-state fMRI scan (BOLD EPI) to one T1w scan and list the Image IDs to download.

## 🟩 Input

Save the [IDA exports](docs/01_01_request_adni_access.md#export-the-collections) and [quality tables](docs/01_02_check_source_quality.md) together in `$ADNI_WORK_DIR/Step01_selection/1.clinical-data/`.

- `EPI.csv` lists resting-state BOLD scans acquired with echo-planar imaging (EPI). `T1.csv` lists T1-weighted structural scans (T1w).
- `MRIQC.csv`, `NFQ.csv` and the relevant Mayo grades (`MAYO_GO2.csv` for GO/2, `MAYO_ADNI3.csv` for ADNI3).

[![IDA collections and ADNI quality tables determine which BOLD–T1w pairs enter the download list.](../../.github/diagrams/01_selection.png)](../../.github/diagrams/01_selection.png)

<a id="run"></a>

## 🟩 Run 💝

- `REPO` — The full path to the `adni-data-pipeline/` repository from Step 0.
- `ADNI_WORK_DIR` — The full path to the private study folder from Step 0. It contains your Step 1 folder.
- `STEP_NAME` — The folder name for the scan selection records and download list. The default is `Step01_selection`. If you change it, put the input CSV files in that folder’s `1.clinical-data/`.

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

[Check both Image IDs and dates](docs/01_00_select_scans.md) in `Step01_selection/2.selected-data/bids_session_mapping.tsv`. Review held pairs, including ADNI4, in `Step01_selection/2.selected-data/05.pairing-review.csv`.

Each participant’s `2.selected-data/<PTID>/<PTID>_selection.json` contains only their scans, decisions, selected pairs and QC evidence.

```text
$ADNI_WORK_DIR/Step01_selection/
├── 1.clinical-data/
│   ├── EPI.csv
│   ├── T1.csv
│   ├── MRIQC.csv
│   ├── MAYO_ADNI3.csv
│   └── NFQ.csv
├── 2.selected-data/
│   ├── 999_S_0001/999_S_0001_selection.json
│   ├── source-qc/
│   ├── bids_session_mapping.tsv
│   ├── 05.pairing-review.csv
│   ├── 07.run-manifest.json
│   └── 09.download-candidates.txt
└── 3.downloaded-dcm/
```

Download the IDs in `Step01_selection/2.selected-data/09.download-candidates.txt` from IDA. Extract the DICOMs under `Step01_selection/3.downloaded-dcm/` with their original names.

```text
Step01_selection/3.downloaded-dcm/
├── batch-a/ADNI/123_S_4567/Resting_State/2020-01-01_12_00/I801449/
│   └── *.dcm
└── batch-b/ADNI/123_S_4567/MPRAGE/2020-01-04_12_31_36.0/I902451/
    └── *.dcm
```

## 🟩 Next

[Step 2](../🔴02-dicom-to-nifti/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/) · [Mermaid source](../../.github/diagrams/01_selection.mmd)
