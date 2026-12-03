# 🟥 02 · Convert DICOM scans to BIDS

## 🟩 Overview

Convert the selected DICOM series and verify each BOLD–T1w pair against its source image IDs.

<a id="set-the-bids-path"></a>

## 🟩 Set local paths

Set `REPO` to your code checkout. Set `ADNI_WORK_DIR` to the private folder where the pipeline reads selection records and writes `Original/` and `02-bids/`. If you have run stage 01, use the folder containing `01-selection/`. If your downloaded DICOMs are elsewhere, pass their location with `--dicom`. Run the blocks in the same terminal.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
BIDS="$ADNI_WORK_DIR/02-bids/rawdata"
RSFMRI="$REPO/RS-fMRI"
[ -e "$REPO/.git" ] || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
```

On first use, [install the Python environment](../support/docs/00_03_installation.md#install-the-python-environment) and [set up the study folder](../support/docs/00_04_setup.md#choose-a-home-for-your-data).

## 🟩 Convert downloaded DICOMs into participant folders

After stage 01, extract the selected IDA downloads under `$ADNI_WORK_DIR/LONI_download/sourcedata/` and install dcm2niix. You can keep batches inside separate subfolders of this download root. To convert from another location, add `--dicom /path/to/download` to the command below. [Download folder examples](docs/02_04_convert_dicom.md#download-folders) · [Stage software](../support/docs/00_03_installation.md#stage-software)

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/02-bids/code/02_00_prepare_bids.py" "$BIDS" original
```

Look under `$ADNI_WORK_DIR/Original/<participant>/EPI/` for resting-state images and `T1/` for structural images. Each NIfTI and its JSON sidecar share a filename stem containing the participant, modality, acquisition date and ADNI Image ID. [Example output](docs/02_04_convert_dicom.md#participant-folders)

## 🟩 Organize the converted images as BIDS

Run `convert` to read the NIfTI/JSON pairs in `$ADNI_WORK_DIR/Original/` and build `$BIDS`. You can start here with an existing `Original/` tree, including when you have no stage 01 receipt. To read participant folders stored elsewhere, pass their root with `--original /path/to/Original`. [Input requirements](docs/02_04_convert_dicom.md#start-from-existing-participant-folders)

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/02-bids/code/02_00_prepare_bids.py" "$BIDS" convert
```

## 🟩 Verify the BOLD–T1w pairs

Review `sourcedata/conversion/conversion-audit.tsv` inside BIDS, then verify the pairs. Binding a standalone conversion requires a reviewed stage 01 selection and independent conversion evidence. For an existing BIDS conversion, start here with the [conversion evidence](docs/02_08_verify_image_pairs.md).

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/02-bids/code/02_00_prepare_bids.py" "$BIDS" bind
```

[Code](code/) · [Guide](docs/02_00_prepare_bids.md)

We kept 02.06–02.18 unchanged and adapted 02.01–02.02 and 02.04–02.05 from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
