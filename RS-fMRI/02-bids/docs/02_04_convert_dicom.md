# 📦 Convert selected Image IDs to BIDS

Install dcm2niix on your PATH to convert DICOM downloads. The stage 01 selection receipt identifies the download list and candidate registry. [Stage 02 commands](../README.md)

## Download folders

Point `nifti --dicom` to the common root of the extracted downloads, or to a single participant directory. The default root is `$ADNI_WORK_DIR/LONI_download/sourcedata/`. The following examples show two selected series within that root.

```text
batch-a/ADNI/999_S_9999/Resting_State/2020-01-01_12_00/I901/
batch-b/ADNI/999_S_9999/MPRAGE/2019-12-30_12_31_36.0/I902/
```

The converter searches for the participant directory and the selected Image ID directory at any depth. Between them it needs one unambiguous acquisition date. The participant and date must match the stage 01 selection. An absent selected ID is reported as missing. Missing or conflicting folder identity or date evidence, and multiple folders for one selected Image ID, hold that series for review. In the chosen NIfTI folder’s `sourcedata/conversion/conversion-audit.tsv`, the `dicom_source_dirs` column lists the full matching folder paths for each selected ID. The adjacent per-series JSON record lists the DICOM files used in a successful conversion.

## Participant folders

After stage 01 selection and download, run the stage 02 `nifti` command. It reads the selected Image IDs from the receipt and converts their DICOM series directly. The example below uses the default output folder and a synthetic participant with an EPI and a T1w acquired two days earlier.

```text
nifti_from_dicom/
└── 999_S_9999/
    ├── EPI/
    │   ├── 999_S_9999_EPI_2020-01-01_I901.nii.gz
    │   └── 999_S_9999_EPI_2020-01-01_I901.json
    └── T1/
        ├── 999_S_9999_T1_2019-12-30_I902.nii.gz
        └── 999_S_9999_T1_2019-12-30_I902.json
```

Each series uses its own acquisition date and Image ID. The Image ID distinguishes repeat acquisitions of the same modality on the same date. [Run the conversion](../README.md)

## How an Image ID reaches BIDS

1. `nifti` looks up the selected Image ID recursively under the download root. The Stage 1 download list contains the unique Image IDs in the approved pairs. A T1 used by two EPI scans is converted once.
2. It checks the folder identity and the series UID of **every DICOM instance** against the registry. Available DICOM dates, recognizable participant IDs and ADNI IDs in source filenames must agree. It records the original instance hashes and runs dcm2niix once on those staged inputs.
3. In your NIfTI folder, review `sourcedata/conversion/conversion-audit.tsv` for missing or held Image IDs. The `series/` folder beside the audit holds per-ID source evidence. If a download is incomplete, `nifti` returns a nonzero status and retains successfully converted pairs. Use a fresh output folder after correcting the input.
4. Pass the same folder to `convert`. Each row of the Stage 1 mapping names one session. A session is published when both acquisitions pass conversion checks. Repeated EPI acquisitions on the same day get separate sessions, and a shared T1w appears in each mapped session.
5. Inspect `bids/sourcedata/conversion/conversion-audit.tsv` for the status of each session and Image ID. The adjacent `conversion-hashes.csv` links each published BIDS path to the corresponding source and hashes.
6. `bind` reads the recorded fingerprints and checks the images, headers, acquisition identity and Stage 1 pairing policy. Missing phase direction, unverified slice timing or pending source QC can still hold a converted pair. For reviewed Philips timing, prepare a fresh conversion with `--philips-nfq` and the Stage 1 NFQ file. See [pair verification](02_08_verify_image_pairs.md) and [Philips timing review](02_05_restore_philips_slice_timing.md).

The two acquisitions above yield this private dataset. The mapping records both dates, both Image IDs, both visits when available, and the signed number of days from EPI to T1w.

```text
bids/
├── dataset_description.json
├── participants.tsv
└── sub-999S9999/
    └── ses-EPII901T1I902/
        ├── anat/
        │   ├── sub-999S9999_ses-EPII901T1I902_T1w.json
        │   └── sub-999S9999_ses-EPII901T1I902_T1w.nii.gz
        ├── func/
        │   ├── sub-999S9999_ses-EPII901T1I902_task-rest_bold.json
        │   └── sub-999S9999_ses-EPII901T1I902_task-rest_bold.nii.gz
        └── sub-999S9999_ses-EPII901T1I902_scans.tsv
```

## Start from existing participant folders

From `RS-fMRI/`, set `NIFTI_DIR` to the folder containing the participant directories and pass it directly to `convert`. A relative path starts in your current working directory. For example, if your images are in your study’s `Original/` folder, use its path.

```sh
NIFTI_DIR="$ADNI_WORK_DIR/Original"
.venv/bin/python 02-bids/code/02_00_prepare_bids.py "$ADNI_WORK_DIR/bids" convert "$NIFTI_DIR"
```

With a stage 01 receipt, the command matches the selected participant, modality, date and Image ID to the corresponding files. Without a selection receipt, a historical standalone import uses date-based sessions because the filenames carry no pairing decision. To verify pairs from that standalone conversion, supply the reviewed stage 01 selection and independent conversion evidence to `bind`. [Pair verification](02_08_verify_image_pairs.md)

## Convert corrected downloads

For corrected downloads, choose a fresh NIfTI folder and a fresh BIDS destination. The commands below write to and read from the same NIfTI folder. To read an extracted DICOM download elsewhere, pass the common download root or a participant directory to `nifti --dicom`. For an existing workflow that converts directly from DICOM to BIDS, pass `convert --dicom /path/to/extracted/DICOMs`.

```sh
ADNI_WORK_DIR="$HOME/adni-work"
NIFTI_DIR="$ADNI_WORK_DIR/revised NIfTI"
.venv/bin/python 02-bids/code/02_00_prepare_bids.py "$ADNI_WORK_DIR" nifti "$NIFTI_DIR"
.venv/bin/python 02-bids/code/02_00_prepare_bids.py "$ADNI_WORK_DIR" convert "$NIFTI_DIR" --bids "$ADNI_WORK_DIR/02-bids/revised-rawdata"
```

Review its conversion audit before creating a fresh binding.

```sh
.venv/bin/python 02-bids/code/02_00_prepare_bids.py "$ADNI_WORK_DIR" bind --bids "$ADNI_WORK_DIR/02-bids/revised-rawdata" --binding-dir "$ADNI_WORK_DIR/02-bids/revised-binding"
```

## Evidence and references

[dcm2niix](https://github.com/rordenlab/dcm2niix) · [BIDS MRI specification](https://bids-specification.readthedocs.io/en/stable/modality-specific-files/magnetic-resonance-imaging-data.html) · [Stage evidence](../../support/docs/00_09_stage_evidence.md#stage-4)
