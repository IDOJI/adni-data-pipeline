# 🟥 02 · Convert DICOM scans to BIDS

## 🟩 Overview

Convert the selected DICOM series and verify each BOLD–T1w pair against its source image IDs.

<a id="set-the-bids-path"></a>

## 🟩 Set local paths

Set `REPO` to your local checkout or its new location and `STUDY` to your private study folder outside the repository. Run the blocks in the same terminal.

```sh
REPO="$HOME/adni-data-pipeline"
STUDY="/absolute/path/to/my ADNI study"
BIDS="$STUDY/02-bids/rawdata"
RSFMRI="$REPO/RS-fMRI"
[ -e "$REPO/.git" ] || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
```

On first use, [install the Python environment](../support/docs/00_03_installation.md#install-the-python-environment) and [set up the study folder](../support/docs/00_04_setup.md#choose-a-home-for-your-data).

## 🟩 Convert new DICOMs

Install dcm2niix and extract new DICOMs under `$STUDY/LONI_download/sourcedata/` before converting them. [Stage software](../support/docs/00_03_installation.md#stage-software)

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/02-bids/code/02_00_prepare_bids.py" "$BIDS" convert
```

## 🟩 Verify the BOLD–T1w pairs

Review `sourcedata/conversion/conversion-audit.tsv` inside BIDS, then verify the pairs. For an existing BIDS conversion, start here with the [conversion evidence](docs/02_08_verify_image_pairs.md).

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/02-bids/code/02_00_prepare_bids.py" "$BIDS" bind
```

[Code](code/) · [Guide](docs/02_00_prepare_bids.md)

We kept 02.06–02.18 unchanged and adapted 02.01–02.02 and 02.04–02.05 from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
