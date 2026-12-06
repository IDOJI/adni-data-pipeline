# 🗂️ Set up your study folder

You need two folders. The repository holds the **code**. A separate private folder holds **your data and results**.

## Open the code folder

Follow [installation](00_03_installation.md) once. Set `REPO` to that checkout in each new terminal.

```sh
REPO="$HOME/adni-data-pipeline"
```

## Choose a home for your data

Choose a private folder outside the code checkout for your ADNI inputs, selection records and results. The example uses `$HOME/adni-work`. If you have already run stage 01, use the folder containing `01-selection/`.

```sh
export ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
mkdir -p "$ADNI_WORK_DIR/collections" "$ADNI_WORK_DIR/LONI_download/clindata" "$ADNI_WORK_DIR/review"
```

Pass `"$ADNI_WORK_DIR"` to all seven stages. Stage 01 reads the collection and QC tables there. Stage 02 creates and verifies the `bids/` dataset. Stage 03 finds that dataset and its binding receipt in the study folder. Stages 04–07 use the processing records and results from the same study.

**[Start with stage 01](../../01-selection/README.md)**

## Study folder layout

| Inside your study folder | Contents |
|---|---|
| `collections/` | Scan lists exported from ADNI |
| `LONI_download/clindata/` | ADNI quality and clinical tables |
| `LONI_download/sourcedata/` | Extracted DICOM series, optionally grouped in download batch folders |
| `nifti_from_dicom/` | Default location for converted NIfTI and JSON by participant and modality. To choose another folder, pass its path after `nifti` and `convert`. |
| `metadata/` | Approved subject list and Image ID session mapping with both acquisition dates |
| `bids/` | Raw BIDS dataset with one session per approved EPI–T1 pair |
| `derivatives/{fmriprep,xcp_d}/` | Validated preprocessing and postprocessing outputs |
| `work/{fmriprep,xcp_d}/` | Execution-specific intermediate files |
| `review/` | Reviewed exclusions, scanner labels and external conversion records |
| `license.txt` and `templateflow/` | FreeSurfer license and downloaded templates for step 3 |

The scripts create `01-selection/`, `02-bids/`, `03-imaging/` and `04-harmonization/` here as you run them. These data paths also apply to earlier studies. The [stage folder examples](00_18_study_folder_by_stage.md) show where each handoff and result lands.

## Error workbook

The stage 01–07 commands append errors to `$ADNI_WORK_DIR/metadata/pipeline_errors.xlsx` after resolving the study folder. The first error, hold or skip creates the file. The **Errors** sheet records the UTC time, stage, command, participant and Image IDs when available, reason, evidence path and run ID. Filter by run ID to review one invocation. A retry can add a new record for the same scan.

The workbook includes selection holds, DICOM or BIDS conversion and binding holds, and MRIQC, fMRIPrep and XCP-D execution failures or skips reported by the imaging commands. Detailed audits and container logs stay in their stage folders. Earlier audit files remain available at their original paths. Keep the workbook in the private study folder.

<a id="external-bids"></a>

## BIDS stored outside the study folder

Earlier studies can keep BIDS in `02-bids/rawdata`. If `bids/` or `02-bids/rawdata` links to an existing dataset on another drive, pass the study folder as usual. To bind a dataset elsewhere without a link, supply its path and the ADNI work directory. Stage 02 requires the stage 01 selection and conversion evidence. [Binding requirements](../../02-bids/docs/02_08_verify_image_pairs.md)

```sh
BIDS="/absolute/path/to/external/BIDS"
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/02-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" bind --bids "$BIDS"
```

To preprocess the verified pairs, run this in the same terminal.

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/03-preprocessing/code/03_00_preprocess.py" "$ADNI_WORK_DIR" --bids "$BIDS"
```

For stages 04–07, pass `"$ADNI_WORK_DIR"` as the first argument to use that study’s derivatives and review records.
