# 🟥 Step 1 · Select resting-state fMRI and T1w scans

## 🟩 Purpose

Match each eligible resting-state fMRI scan (EPI) to one T1w scan and list the Image IDs to download.

## 🟩 Input

Under `$ADNI_WORK_DIR`, save the [IDA exports](docs/01_01_request_adni_access.md#export-the-collections) and [quality tables](docs/01_02_check_source_quality.md).

- `collections/` — `EPI.csv` and `T1.csv`.
- `LONI_download/clindata/` — `MRIQC.csv`, `NFQ.csv` and the relevant Mayo grades (`MAYO_GO2.csv` for GO/2, `MAYO_ADNI3.csv` for ADNI3).

[![IDA collections and ADNI quality tables determine which EPI–T1w pairs enter the download list.](../../.github/diagrams/01_selection.png)](../../.github/diagrams/01_selection.png)

<a id="run"></a>

## 🟩 Run

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴01-selection/code/01_00_select_scans.py" "$ADNI_WORK_DIR"
```

<a id="output"></a>

## 🟩 Output

[Check both Image IDs and dates](docs/01_00_select_scans.md) in `metadata/bids_session_mapping.tsv`. Review held pairs, including ADNI4, in `01-selection/images/05.pairing-review.csv`.

Download the IDs in `01-selection/images/09.download-candidates.txt` from IDA. Extract the DICOMs under `LONI_download/sourcedata/` with their original names.

```text
sourcedata/
├── batch-a/ADNI/123_S_4567/Resting_State/2020-01-01_12_00/I801/
│   └── *.dcm
└── batch-b/ADNI/123_S_4567/MPRAGE/2020-01-04_12_31_36.0/I902/
    └── *.dcm
```

## 🟩 Next

[Step 2](../🔴02-dicom-to-nifti/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/) · [Mermaid source](../../.github/diagrams/01_selection.mmd)
