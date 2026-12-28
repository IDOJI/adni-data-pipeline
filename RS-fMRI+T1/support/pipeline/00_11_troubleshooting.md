# Troubleshooting

Use the current [eight stage READMEs](../../README.md#steps-and-commands) for commands and expected outputs. Keep the repository checkout separate from the private study folder.

## Setup and inputs

- **A command uses the wrong Python environment.** From `RS-fMRI+T1/`, activate `.venv` with `. .venv/bin/activate`. Recheck setup with `python support/workflow/00_03_inspect_pipeline.py doctor`.
- **A stage cannot find files.** Pass the same absolute study folder to each stage command. Step 1 reads `collections/` and `LONI_download/clindata/`; Step 2 reads extracted series under `LONI_download/sourcedata/`. Review the [study-folder guide](../../00-installation/README.md#prepare-the-private-study-folder) for exact locations.
- **Step 2 cannot find dcm2niix.** Install it as described in [Step 0](../../00-installation/README.md#stage-software), then check `command -v dcm2niix`.

## Steps 1–3 · Selection, conversion and BIDS

- **A selected Image ID is missing or held.** Check the Step 1 download candidates and extracted series folder. Review `sourcedata/conversion/conversion-audit.tsv` in the NIfTI output or BIDS dataset, plus the adjacent `series/I<number>.log`. Correct the input and use a fresh destination for a new conversion. See the [Step 2 guide](../../02-dicom-to-nifti/docs/02_00_convert_dicom.md).
- **A BIDS pair is not ready.** Review the Step 3 binding manifest and `metadata/pipeline_errors.xlsx`. Missing or invalid BOLD `PhaseEncodingDirection` is recorded as a skip. Use the documented [phase-encoding recovery](../../03-bids/docs/02_00_prepare_bids.md#restore-a-missing-phase-encoding-direction) only when its evidence supports it.
- **Philips slice timing is missing.** dcm2niix may not recover Philips timing from DICOM. Use the current [Step 3 BIDS guide](../../03-bids/README.md) and inspect its audit before preprocessing.

## Steps 4–5 · Preprocessing and denoising

- **Docker cannot start or an image is missing.** Check `docker info`, the Step 0 pinned image setup and available disk/memory. The image loader verifies the expected digest and `linux/amd64` architecture.
- **MRIQC cohort flags fail due to R packages.** Step 7 cohort flags require R with tidyverse, ggrain, shadowtext, patchwork and `rrobot` exposing `SHASH_out(..., iso_seed=...)`. See [fixed-seed settings](../../04-preprocessing/docs/03_01_fixed_seed_settings.md).
- **A session fails in fMRIPrep or XCP-D.** Inspect its execution receipt, crash report and container log. Check the FreeSurfer license, populated TemplateFlow cache, available resources and BIDS inputs before creating a fresh attempt. Do not reuse a working directory after changing scientific settings.

## Steps 6–8 · Export, review and harmonization

- **Exported scans do not match the reviewed cohort.** Check the Step 6 manifest and Step 7 finalized imaging decisions. A successful export alone does not establish inclusion.
- **The final sample-size cascade increases or counts disagree.** Review the cohort preview and finalization receipts, then check the [Step 7 guide](../../07-quality-control/README.md). Pending or held evidence must remain visible and cannot be silently counted as eligible.
- **Harmonization drops a scanner group or participant.** Inspect the Step 8 input audit, site/scanner groups and model-design diagnostics before fitting. Follow the [Step 8 guide](../../08-harmonization/README.md).

For archived Clinica utilities, use the materials explicitly kept under [`legacy/clinica`](../../legacy/clinica/). They are not current stage commands.
