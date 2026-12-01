# 🗂️ Set up your study folder

You need two folders. The repository holds the **code**. A separate private folder holds **your data and results**.

## Open the code folder

Follow [installation](00_03_installation.md) once. Set `REPO` to that checkout in each new terminal.

```sh
REPO="$HOME/adni-data-pipeline"
RSFMRI="$REPO/RS-fMRI"
```

## Choose a home for your data

Reuse the `STUDY` path from your stage README. If you are starting here, replace the example with your private study folder.

```sh
export STUDY="${STUDY:-/absolute/path/to/my ADNI study}"
mkdir -p "$STUDY/collections" "$STUDY/LONI_download/clindata" "$STUDY/review"
```

Each stage README takes one path, `<study>/02-bids/rawdata`. Stage 01 uses its parent study to find the collection and QC tables. Stage 02 creates or binds the BIDS dataset. Stages 03–07 use the same path to find the verified inputs and earlier results for that study.

**[Start with stage 01](../../01-selection/README.md)**

## Study folder layout

| Inside your study folder | Contents |
|---|---|
| `collections/` | Scan lists exported from ADNI |
| `LONI_download/clindata/` | ADNI quality and clinical tables |
| `LONI_download/sourcedata/` | Unzipped DICOM images, starting with the participant folders |
| `review/` | Reviewed exclusions, scanner labels and external conversion records |
| `license.txt` and `templateflow/` | FreeSurfer license and downloaded templates for step 3 |

The scripts create `01-selection/`, `02-bids/`, `03-imaging/` and `04-harmonization/` here as you run them. These data paths also apply to earlier studies. The repository groups the commands into [seven stages](../../README.md).

<a id="external-bids"></a>

## BIDS stored outside the study folder

If `<study>/02-bids/rawdata` links to an existing BIDS dataset on another drive, use that study-side path in the README commands. To bind a dataset elsewhere without a link, supply its path and the study folder. Stage 02 requires the stage 01 selection and conversion evidence. [Binding requirements](../../02-bids/docs/02_08_verify_image_pairs.md)

```sh
BIDS="/absolute/path/to/external/BIDS"
"$RSFMRI/.venv/bin/python" "$RSFMRI/02-bids/code/02_00_prepare_bids.py" "$STUDY" bind --bids "$BIDS"
```

To preprocess the verified pairs, run this in the same terminal.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/03-preprocessing/code/03_00_preprocess.py" "$STUDY" --bids "$BIDS"
```

For stages 04–07, pass `"$STUDY"` as the first argument to use that study’s derivatives and review records.
