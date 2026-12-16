# 🟥 Step 1 · Select resting-state fMRI and T1-weighted scans

## 🟩 Purpose

Choose one anatomical T1w reference for each resting-state BOLD (EPI) acquisition. The selection uses Image IDs, actual scan dates and source quality records. Ties and missing evidence stay under review.

<a id="input"></a>

## 🟩 Required inputs

Use [ADNI access](docs/01_01_request_adni_access.md) to obtain the following inputs before downloading the selected images.

| Location in the study | What to supply |
|---|---|
| `collections/EPI.csv` and `collections/T1.csv` | IDA collection exports with acquisition dates. Retain scan age for Step 8. |
| `LONI_download/clindata/MRIQC.csv` | The ADNI acquisition table, distinct from MRIQC software reports |
| `LONI_download/clindata/` | Applicable `MAYO_GO2.csv`, `MAYO_ADNI3.csv`, `DELMRSCANS.csv` and `NFQ.csv` exports |

[Source quality tables](docs/01_02_check_source_quality.md) · [Pairing rules and phase coverage](docs/01_04_pairing_criteria.md)

<a id="run"></a>

## 🟩 Run

[Set up Python](../support/docs/00_03_installation.md#install-the-python-environment) once. Use the same [study folder](../support/docs/00_04_setup.md) throughout. These defaults preserve paths already set in this terminal.

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
```

<a id="select-image-ids"></a>

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/01-selection/code/01_00_select_scans.py" "$ADNI_WORK_DIR"
```

<a id="results"></a>

## 🟩 Expected outputs

Open `metadata/selected_subject_list.csv` and `metadata/bids_session_mapping.tsv` for one row per selected pair. The selection receipt at `01-selection/images/07.run-manifest.json` binds the mapping and the unique download IDs in `01-selection/images/09.download-candidates.txt`.

## 🟩 Verify

Check the selected count and review `01-selection/images/05.pairing-review.csv`. A T1w scan can serve several EPI scans and appears only once in the download list. A positive `interval_days` means the T1w was acquired later. [Worked example](../support/reproducibility/00_07_run_examples.md#offline-image-id-pairing-example)

## 🟩 Next step

Download the selected Image IDs from ADNI IDA and follow [Step 2](../02-dicom-to-nifti/README.md) for DICOMs. For participant NIfTI/JSON folders, go to [Step 3](../03-bids/README.md).

<a id="code-and-guides"></a>

[Code](code/) · [Stage guide](docs/01_00_select_scans.md) · [All guides](docs/)
