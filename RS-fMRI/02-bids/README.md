# 🟥 02 · Convert DICOM scans to BIDS

## 🟩 Overview

Convert the selected DICOM series and verify each BOLD–T1w pair against its source image IDs.

<a id="set-the-bids-path"></a>

## 🟩 Set local paths

Set `REPO` to your code checkout. If you already have `Original/`, set `ADNI_WORK_DIR` to its **parent folder** outside the checkout. The example assumes `Original/` is at `$HOME/adni-work/Original/`. Replace `$HOME/adni-work` with the path to your own folder. If you have run stage 01, use the folder containing `01-selection/`. Run the blocks in the same terminal.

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

If you already have participant NIfTI/JSON pairs in `Original/`, start here and skip the DICOM conversion above. Run `convert` to create the BIDS dataset. To read participant folders stored elsewhere, pass their root with `--original /path/to/Original`. [Input requirements](docs/02_04_convert_dicom.md#start-from-existing-participant-folders)

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/02-bids/code/02_00_prepare_bids.py" "$BIDS" convert
```

Starting with only `Original/`, the work folder looks like this after `convert`.

```text
$HOME/adni-work/         # ADNI_WORK_DIR
├── Original/            # Existing NIfTI/JSON input
│   └── 999_S_9999/
│       ├── EPI/
│       └── T1/
└── 02-bids/
    └── rawdata/         # BIDS dataset created by convert
```

`01-selection/` appears only when you run stage 01 with the ADNI collection and QC tables. You can run `convert` before that step.

## 🟩 Verify the BOLD–T1w pairs

Review `sourcedata/conversion/conversion-audit.tsv` inside BIDS, then verify the pairs. Binding a standalone conversion requires a reviewed stage 01 selection and independent conversion evidence. For an existing BIDS conversion, start here with the [conversion evidence](docs/02_08_verify_image_pairs.md).

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/02-bids/code/02_00_prepare_bids.py" "$BIDS" bind
```

[Code](code/) · [Guide](docs/02_00_prepare_bids.md)

We kept 02.06–02.18 unchanged and adapted 02.01–02.02 and 02.04–02.05 from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
