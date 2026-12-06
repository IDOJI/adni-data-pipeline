# 📦 Step 2 · Convert DICOM scans to NIfTI

## Input

Use the DICOM series downloaded for the Image IDs selected in [Step 1](../../01-selection/README.md). If you already have NIfTI and JSON files from `Original.zip`, start at [Step 3 · Convert NIfTI to BIDS](../README.md#run).

<a id="download-folders"></a>

### Download folders

Extract the downloads under `$ADNI_WORK_DIR/LONI_download/sourcedata/`. The following examples show two selected series within that root.

```text
batch-a/ADNI/999_S_9999/Resting_State/2020-01-01_12_00/I901/
batch-b/ADNI/999_S_9999/MPRAGE/2020-01-04_12_31_36.0/I902/
```

<a id="run"></a>

## Run

[Install dcm2niix](../../support/docs/00_03_installation.md#stage-software) and set the two paths in the same terminal.

- **`REPO`** — the existing local `adni-data-pipeline` checkout.
- **`ADNI_WORK_DIR`** — the private study folder containing the Step 1 selection and the extracted DICOMs.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
```

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/02-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" nifti
```

To choose the output folder, use `nifti "/path/to/new NIfTI folder"`. For DICOM downloads elsewhere, append `--dicom "/path/to/downloads"`. This can point to the common download root or a single participant folder.

<a id="participant-folders"></a>

## Results

The default output is `$ADNI_WORK_DIR/nifti_from_dicom/`. The participant and modality layout matches the extracted `Original.zip`. Each NIfTI/JSON pair keeps its acquisition date and Image ID.

```text
nifti_from_dicom/
└── 999_S_9999/
    ├── EPI/
    │   ├── 999_S_9999_EPI_2020-01-01_I901.nii.gz
    │   └── 999_S_9999_EPI_2020-01-01_I901.json
    └── T1/
        ├── 999_S_9999_T1_2020-01-04_I902.nii.gz
        └── 999_S_9999_T1_2020-01-04_I902.json
```

Pass this folder to [Step 3 · Convert NIfTI to BIDS](../README.md#run).

## Review source and conversion evidence

`nifti` searches recursively for each selected Image ID under the download root and converts each unique scan once. It checks the participant, one unambiguous acquisition date, and the UID of every DICOM instance against the Step 1 records. Missing series, conflicting identities or multiple matching folders are held for review.

Inspect `sourcedata/conversion/conversion-audit.tsv` in the NIfTI output folder. The `dicom_source_dirs` column lists the matching DICOM folders. The adjacent `series/` records contain the instance hashes. An incomplete download returns a nonzero exit status and retains the successfully converted scans. Use a fresh NIfTI folder after correcting the input.

<a id="how-an-image-id-reaches-bids"></a><a id="start-from-existing-participant-folders"></a><a id="convert-corrected-downloads"></a>

For an existing NIfTI folder or a revised BIDS destination, use the [BIDS conversion guide](02_00_prepare_bids.md).

## Evidence and references

[dcm2niix](https://github.com/rordenlab/dcm2niix) · [BIDS MRI specification](https://bids-specification.readthedocs.io/en/stable/modality-specific-files/magnetic-resonance-imaging-data.html) · [Stage evidence](../../support/docs/00_09_stage_evidence.md#stage-4)
