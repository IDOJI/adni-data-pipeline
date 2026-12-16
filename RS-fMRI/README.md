# 🟥 Resting-state fMRI and T1w

## 🟩 Start a study

[Try three synthetic BOLD scans](support/reproducibility/00_07_run_examples.md#offline-image-id-pairing-example) · [Process public images](support/reproducibility/00_07_run_examples.md#real-public-image-example) · [Return to all workflows](../README.md)

For your own data, [install the software](support/docs/00_03_installation.md) and [set up a private study folder](support/docs/00_04_setup.md). Keep `REPO` and `ADNI_WORK_DIR` in the same terminal. Every study command takes the private folder as its first argument.

| What you have | Start here |
|---|---|
| IDA collections and QC records | Run [Step 1](01-selection/README.md) before downloading the images. |
| DICOMs selected in Step 1 | Run [Step 2](02-dicom-to-nifti/README.md) to get participant NIfTI/JSON folders. |
| Participant NIfTI/JSON folders | Keep the Step 1 selection and skip to [Step 3](03-bids/README.md#run). |
| Existing ADNI BIDS files | Bring the reviewed selection and conversion evidence to [Step 3 verification](03-bids/README.md#verify-the-boldt1w-pairs). |
| A study already in progress | Check the [study folder](support/docs/00_18_study_folder_by_stage.md) and resume after the last verified output. |

<a id="select"></a><a id="convert"></a><a id="process"></a><a id="harmonize"></a><a id="structure"></a><a id="steps-and-commands"></a>

## 🟩 Pipeline steps

Use these eight steps for execution. File prefixes, output directories and [protocol method IDs](support/docs/00_01_protocol_index.md) retain their original numbering for compatibility.

| Step and command | What to check before continuing |
|---|---|
| [1 · Select BOLD and T1w scans](01-selection/README.md) | Both Image IDs and acquisition dates in `metadata/bids_session_mapping.tsv` |
| [2 · Convert DICOM to NIfTI](02-dicom-to-nifti/README.md) | Matching NIfTI/JSON files in the participant’s `EPI/` and `T1/` folders |
| [3 · Build BIDS and verify pairs](03-bids/README.md) | The execution manifest and binding receipt in `02-bids/binding/` |
| [4 · Run MRIQC and fMRIPrep](04-preprocessing/README.md) | Session reports, confounds and `03-imaging/preprocessed-pairs.json` |
| [5 · Denoise and compute connectivity](05-postprocessing/README.md) | Successful XCP-D runs and any QC skips |
| [6 · Export tables and matrices](06-export/README.md) | Each run’s `scans.tsv` entry and labelled `fc.tsv` |
| [7 · Review imaging and clinical eligibility](07-quality-control/README.md) | Preview, resolve reviews, then compare final imaging decisions with `inclusion_audit.tsv` |
| [8 · Harmonize connectivity with ComBat](08-harmonization/README.md) | Scanner audit, cohort design and original versus adjusted edges |

Stop after Step 4 for fMRIPrep derivatives. Step 6 is an export for inspection. Step 7 uses the completed imaging runs directly and requires human review. Step 8 is optional for a cross-sectional cohort.

<a id="archive-commands"></a>

## 🟩 Pack, verify and merge participants

Use this optional utility after a batch finishes. Keep all visits of a participant in one study. The utility reads the original study in place and writes into a new directory. Keep the originals until you have verified the archive and checked the restored data. ZIPs contain identifiable study data and are unencrypted.

### 🟨 Pack one study per machine

Run these commands from the repository root. Set the paths for each machine. A legacy batch with `inputs/raw/`, `sources/`, `runs/` and `results/` can also be the input. The dry run lists participants and recorded statuses without scanning the image payloads.

```sh
REPO="${REPO:-$PWD}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
ARCHIVE_DIR="${ARCHIVE_DIR:-$HOME/adni-archives/site-a}"
COHORT_DIR="${COHORT_DIR:-$HOME/adni-cohort}"
PYTHON="$REPO/RS-fMRI/.venv/bin/python"
ARCHIVE="$REPO/RS-fMRI/support/workflow/00_26_archive.py"

"$PYTHON" "$ARCHIVE" pack "$ADNI_WORK_DIR" --dry-run
"$PYTHON" "$ARCHIVE" pack "$ADNI_WORK_DIR" --output "$ARCHIVE_DIR"
```

For external inputs append `--original "/path/to/participant-folders"` or `--bids "/path/to/bound-bids"` to both commands. Use the same folders used for conversion and processing. The default inputs are `nifti_from_dicom/` and `bids/`. Use `--include-work` when temporary calculations are needed. Keep licenses, TemplateFlow, original DICOM collections and clinical source tables separately. The archive is for data transfer and review. Resume unfinished workers in their original study.

Each participant gets a ZIP named by PTID with a `manifest.json` covering file paths, sizes and SHA-256 hashes. Repeated content within one ZIP is stored once. Use `merge` to reconstruct the original paths. Retain `cohort_metadata.zip`, `archive-index.json` and `processing_master.xlsx` with the participant ZIPs. The workbook includes held and failed participants. A successful transfer confers no research inclusion.

### 🟨 Verify before and after transfer

```sh
"$PYTHON" "$ARCHIVE" verify "$ARCHIVE_DIR"
```

To inspect a single package use `verify "$ARCHIVE_DIR/999_S_9999.zip"` with its actual filename. Whole-directory verification additionally checks the inventory, workbook and archive hashes. Keep a trusted copy of the index for integrity checks.

### 🟨 Merge into a fresh cohort

Choose one command. For a single archive set use

```sh
"$PYTHON" "$ARCHIVE" merge "$ARCHIVE_DIR" --output "$COHORT_DIR"
```

For two independent machines use

```sh
"$PYTHON" "$ARCHIVE" merge "$ARCHIVE_DIR" "$HOME/adni-archives/site-b" --output "$COHORT_DIR"
```

The command rechecks every package before publication. Conflicting IDs, duplicate participants, incompatible processing policies and conflicting shared paths stop the merge. Check `bids/participants.tsv`, `derivatives/`, `metadata/bids_session_mapping.tsv`, `processing_master.xlsx` and the source records under `archive-records/`. Output directories must be new.

For complete current Image ID study sets, check for `pending_review` in `metadata/archive-merge.json`. Set `ADNI_WORK_DIR="$COHORT_DIR"` and repeat [Step 7](07-quality-control/README.md#run) starting at `iqms`. The combined review uses the source execution evidence and phase check recorded at packing. Supply reviewed `--scan-links` and `--source-qc` for the full cohort at clinical review. Historical runtimes, incomplete sets and individual ZIP imports are marked `storage_only`. They do not receive new execution receipts. Step 8 still requires one compatible original XCP-D configuration and the full eligibility evidence.

## 🟩 Find files

- Open the [error workbook](support/docs/00_04_setup.md#error-workbook) at `metadata/pipeline_errors.xlsx` after a hold, skip or failure. Filter by run ID before retrying.
- Each step’s `README.md` has commands and checks. Open `docs/` for methods or `code/` for scripts and settings. [Shared tools](support/README.md)
- [Study folder by stage](support/docs/00_18_study_folder_by_stage.md) · [Validation history](support/docs/00_10_validation.md) · [Proposed pairing study](support/docs/00_19_pairing_study.md)
