# 🗂️ Set up your study folder

You need two folders. The repository holds the **code**. A separate private folder holds **your data and results**.

## Open the code folder

Follow [installation](00_03_installation.md) once. Set `REPO` to that checkout in each new terminal.

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
```

## Choose a home for your data

Choose a private folder outside the code checkout for your ADNI inputs, selection records and results. The example uses `$HOME/adni-work`. If you have already run Step 1, use the folder containing `01-selection/`.

```sh
export ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
mkdir -p "$ADNI_WORK_DIR/collections" "$ADNI_WORK_DIR/LONI_download/clindata" "$ADNI_WORK_DIR/review"
```

Pass `"$ADNI_WORK_DIR"` to each step. Step 2 writes the participant NIfTI/JSON folders there by default. Step 3 creates and verifies `bids/`, using NIfTI files from Step 2 or a folder you supply. Step 4 finds the dataset and binding receipt in the study folder.

**[Start with Step 1](../../01-selection/README.md)**

## Study folder layout

| Inside your study folder | Contents |
|---|---|
| `collections/` | Scan lists exported from ADNI |
| `LONI_download/clindata/` | ADNI quality and clinical tables |
| `LONI_download/sourcedata/` | Extracted DICOM series, optionally grouped in download batch folders |
| `nifti_from_dicom/` | Default folder for converted NIfTI/JSON by participant and modality. For a different folder, pass it after the study path in Step 2 and after `convert` in Step 3. |
| `metadata/` | Approved subject list and Image ID session mapping with both acquisition dates |
| `bids/` | Raw BIDS dataset with one session per approved EPI–T1 pair |
| `derivatives/{fmriprep,xcp_d}/` | Validated preprocessing and postprocessing outputs |
| `work/{fmriprep,xcp_d}/` | Execution-specific intermediate files |
| `review/` | Reviewed exclusions, scanner labels and external conversion records |
| `license.txt` and `templateflow/` | FreeSurfer license and downloaded templates for Step 4 |

The scripts create `01-selection/`, `02-bids/`, `03-imaging/` and `04-harmonization/` as you run them. These folder names retain historical numbering. Follow [Steps 1–8](../../README.md#steps-and-commands) for execution and the [study folder examples](00_18_study_folder_by_stage.md) for file locations.

## Error workbook

The pipeline commands append errors to `$ADNI_WORK_DIR/metadata/pipeline_errors.xlsx` after resolving the study folder. The first error, hold or skip creates the file. The **Errors** sheet records the UTC time, stage, command, participant and Image IDs when available, reason, evidence path and run ID. Filter by run ID to review one invocation. A retry can add a new record for the same scan.

Filter `Command` by `bind` and `Status` by `Skipped` for missing or invalid BOLD `PhaseEncodingDirection`. Step 7 records JSON–Mayo mismatches as `Held` or `Reviewed` during `preview` and `finalize`. Use `review-preview.tsv` for the current comparison and inclusion status of each run.

The workbook includes selection holds, DICOM or BIDS conversion and binding holds, and MRIQC, fMRIPrep and XCP-D execution failures or skips reported by the imaging commands. Detailed audits and container logs stay in their stage folders. Earlier audit files remain available at their original paths. Keep the workbook in the private study folder.

<a id="external-bids"></a>

## BIDS stored outside the study folder

Earlier studies can keep BIDS in `02-bids/rawdata`. If `bids/` or `02-bids/rawdata` links to an existing dataset on another drive, pass the study folder as usual. To bind a dataset elsewhere without a link, supply its path and the ADNI work directory. Step 3 requires the Step 1 selection and conversion evidence. [Binding requirements](../../03-bids/docs/02_08_verify_image_pairs.md)

```sh
BIDS="/absolute/path/to/external/BIDS"
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" bind --bids "$BIDS"
```

For the default binding location, preview the verified pairs in the same terminal. If you specified `--binding-dir` instead, follow [Step 4 for revised datasets](../../04-preprocessing/README.md#revised-binding).

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/04-preprocessing/code/03_00_preprocess.py" "$ADNI_WORK_DIR" \
  --bids "$BIDS" --binding "$ADNI_WORK_DIR/02-bids/binding/07.binding-receipt.json" --dry-run
```

Remove `--dry-run` to start after reviewing the resource allocation. For Steps 5–8, pass `"$ADNI_WORK_DIR"` as the first argument to use that study’s derivatives and review records.
