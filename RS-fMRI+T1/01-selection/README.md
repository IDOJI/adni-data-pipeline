# 🟥 Step 1 · Select resting-state fMRI and T1-weighted scans

## 🟩 Purpose

Choose one T1w reference per resting-state BOLD (EPI) scan and list the Image IDs to download. The current policy selects ADNI GO, 2 and 3. ADNI4 pairs remain under review.

[![IDA collections and ADNI quality tables determine which EPI–T1w pairs enter the download list.](../../.github/diagrams/01_selection.png)](../../.github/diagrams/01_selection.png)

<a id="input"></a>

## 🟩 Required inputs

Save the CSVs under your private study folder. [Request ADNI access](docs/01_01_request_adni_access.md)

- `collections/EPI.csv` and `collections/T1.csv` — export IDA collections with Image ID, Subject ID, Study Date, Phase and Description. Retain age for Step 8.
- `LONI_download/clindata/MRIQC.csv` — use the ADNI Study File to verify each acquisition.
- In `clindata/`, add `MAYO_GO2.csv` for ADNI GO/2, `MAYO_ADNI3.csv` for ADNI3 and `NFQ.csv` for EPI. These files are optional for running the command. Selection requires passing Mayo grades for both scans and a passing NFQ grade for EPI.
- Optional [exclusions](docs/01_02_check_source_quality.md#optional-exclusions) — use `DELMRSCANS.csv` for scan deletion records or `--exclusions FILE` for your reviewed exclusions.

<a id="run"></a>

## 🟩 Run

<a id="select-image-ids"></a>

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/01-selection/code/01_00_select_scans.py" "$ADNI_WORK_DIR"
```

<a id="results"></a>

## 🟩 Expected outputs

- `metadata/selected_subject_list.csv` and `metadata/bids_session_mapping.tsv` contain one row per selected pair.
- `01-selection/images/09.download-candidates.txt` lists each Image ID once, even when several EPI scans share a T1w.
- Keep `01-selection/images/07.run-manifest.json` with the outputs for verification.

## 🟩 Verify

Compare the reported pair count with the mapping. Check both dates and Image IDs. A positive `interval_days` means T1w followed EPI. Review holds in `01-selection/images/05.pairing-review.csv`.

<a id="download-folders"></a>

### Download the selected DICOMs

Download the IDs in `09.download-candidates.txt` from IDA. Extract the DICOMs under `$ADNI_WORK_DIR/LONI_download/sourcedata/` and keep the original filenames.

Synthetic example

```text
sourcedata/
├── batch-a/ADNI/123_S_4567/Resting_State/2020-01-01_12_00/I801/
│   └── *.dcm
└── batch-b/ADNI/123_S_4567/MPRAGE/2020-01-04_12_31_36.0/I902/
    └── *.dcm
```

## 🟩 Next step

[Step 2](../02-dicom-to-nifti/README.md)

<a id="code-and-guides"></a>

# 🟥 References

[Code](code/) · [Stage guide](docs/01_00_select_scans.md) · [All guides](docs/) · [Mermaid source](../../.github/diagrams/01_selection.mmd) · [Worked example](../support/reproducibility/00_07_run_examples.md#offline-image-id-pairing-example)
