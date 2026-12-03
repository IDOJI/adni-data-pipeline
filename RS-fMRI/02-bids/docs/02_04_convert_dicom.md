# 📦 Convert selected Image IDs to BIDS

Install dcm2niix on your PATH to convert DICOM downloads. The stage 01 selection receipt identifies the download list and candidate registry. [Stage 02 commands](../README.md)

## Download folders

Point `original --dicom` to the common root of the extracted downloads, or to a single participant directory. The default root is `$ADNI_WORK_DIR/LONI_download/sourcedata/`. The following examples show two selected series within that root.

```text
batch-a/ADNI/999_S_9999/Resting_State/2020-01-01_12_00/I901/
batch-b/999_S_9999/2020-01-01/MPRAGE/I902/
```

The converter searches for the participant directory and the selected Image ID directory at any depth. Between them it needs one unambiguous acquisition date. The participant and date must match the stage 01 selection. An absent selected ID is reported as missing. Missing or conflicting folder identity or date evidence, and multiple folders for one selected Image ID, hold that series for review. In `Original/sourcedata/conversion/conversion-audit.tsv`, the `dicom_source_dirs` column lists the full matching folder paths for each selected ID. The adjacent per-series JSON record lists the DICOM files used in a successful conversion.

## Participant folders

After stage 01 selection and download, run the stage 02 `original` command. It reads the selected Image IDs from the receipt and converts their DICOM series directly. For a synthetic participant with two scans on the same day, the study folder contains these files.

```text
Original/
└── 999_S_9999/
    ├── EPI/
    │   ├── 999_S_9999_EPI_2020-01-01_I901.nii.gz
    │   └── 999_S_9999_EPI_2020-01-01_I901.json
    └── T1/
        ├── 999_S_9999_T1_2020-01-01_I902.nii.gz
        └── 999_S_9999_T1_2020-01-01_I902.json
```

Each series uses its own acquisition date and Image ID. The Image ID distinguishes repeat acquisitions of the same modality on the same date. [Run the conversion](../README.md)

## How an Image ID reaches BIDS

1. `original` looks up the selected Image ID recursively under the download root. Unselected IDs are ignored. Both download tiers can be converted for inspection.
2. It checks the folder identity and the series UID of **every DICOM instance** against the registry. Available DICOM dates, recognizable participant IDs and ADNI IDs in source filenames must agree. It records the original instance hashes and runs dcm2niix once on those staged inputs.
3. Review `Original/sourcedata/conversion/conversion-audit.tsv` for missing or held Image IDs. The `series/` folder beside the audit holds per-ID source evidence. If a download is incomplete, `original` returns a nonzero status and retains successfully converted pairs. Use a fresh output folder after correcting the input.
4. Run `convert` on the resulting `Original/` folder. It places the T1w or resting BOLD NIfTI and its JSON in `sub-ADNI…/ses-YYYYMMDD/anat/` or `func/`. Each modality has its own run numbers, assigned by ascending Image ID across the full selected list for that day. This keeps repeat acquisitions distinct. The image header and geometry come from dcm2niix. The anonymized sidecar retains the verified series UID and Image ID for private linkage.
5. Inspect `02-bids/rawdata/sourcedata/conversion/conversion-audit.tsv` for the BIDS result per selected ID. Use the adjacent `conversion-hashes.csv` to find the BIDS path and hashes for each converted pair.
6. `bind` reads the recorded fingerprints and checks the images, headers, acquisition identity and Stage 1 pairing policy. Missing phase direction, unverified slice timing or pending source QC can still hold a converted pair. See [pair verification](02_08_verify_image_pairs.md) and [Philips timing review](02_05_restore_philips_slice_timing.md).

## Start from existing participant folders

From `RS-fMRI/`, run the following command on a study containing `Original/`. For a tree elsewhere, append `--original /path/to/Original`.

```sh
.venv/bin/python 02-bids/code/02_00_prepare_bids.py "$ADNI_WORK_DIR" convert
```

With a stage 01 receipt, the command matches the selected participant, modality, date and Image ID to the corresponding files. Without a receipt, it uses the participant folders and filenames to organize the scans as BIDS. To verify pairs from that standalone conversion, supply the reviewed stage 01 selection and independent conversion evidence to `bind`. [Pair verification](02_08_verify_image_pairs.md)

## Convert corrected downloads

For corrected downloads, choose fresh participant and BIDS directories inside your study. Use the same `--original` path for both commands. To read an extracted DICOM download elsewhere, pass the common download root or a participant directory to `original --dicom`. For an existing workflow that converts directly from DICOM to BIDS, pass `convert --dicom /path/to/extracted/DICOMs`.

```sh
ADNI_WORK_DIR="$HOME/adni-work"
.venv/bin/python 02-bids/code/02_00_prepare_bids.py "$ADNI_WORK_DIR" original --original "$ADNI_WORK_DIR/Original-revised"
.venv/bin/python 02-bids/code/02_00_prepare_bids.py "$ADNI_WORK_DIR" convert --original "$ADNI_WORK_DIR/Original-revised" --bids "$ADNI_WORK_DIR/02-bids/revised-rawdata"
```

Review its conversion audit before creating a fresh binding.

```sh
.venv/bin/python 02-bids/code/02_00_prepare_bids.py "$ADNI_WORK_DIR" bind --bids "$ADNI_WORK_DIR/02-bids/revised-rawdata" --binding-dir "$ADNI_WORK_DIR/02-bids/revised-binding"
```

## Evidence and references

[dcm2niix](https://github.com/rordenlab/dcm2niix) · [BIDS MRI specification](https://bids-specification.readthedocs.io/en/stable/modality-specific-files/magnetic-resonance-imaging-data.html) · [Stage evidence](../../support/docs/00_09_stage_evidence.md#stage-4)
