# 🟥 02 · Prepare BIDS

## 🟩 Overview

Convert the selected DICOM series and verify each BOLD–T1w pair against its source image IDs.

## 🟩 Set the BIDS path

From `RS-fMRI/` after [setup](../support/docs/00_04_setup.md), replace the study folder in the BIDS path below.

```sh
BIDS="/absolute/path/to/my ADNI study/02-bids/rawdata"
```

## 🟩 Convert new DICOMs

For new downloads, extract the DICOMs under `LONI_download/sourcedata/` in your study and run the conversion.

```sh
.venv/bin/python 02-bids/code/02_00_prepare_bids.py "$BIDS" convert
```

## 🟩 Verify the BOLD–T1w pairs

Review `sourcedata/conversion/conversion-audit.tsv` inside BIDS, then verify the pairs. For an existing BIDS conversion, start here with the [conversion evidence](docs/02_08_verify_image_pairs.md).

```sh
.venv/bin/python 02-bids/code/02_00_prepare_bids.py "$BIDS" bind
```

[Code](code/) · [Guide](docs/02_00_prepare_bids.md)

We kept 02.06–02.18 unchanged and adapted 02.01–02.02 and 02.04–02.05 from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
