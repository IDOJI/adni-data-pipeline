# Troubleshooting

Use the current [stage READMEs](../../README.md#steps-and-commands) for commands and expected outputs. Keep the repository checkout separate from the private study folder.

## Setup and inputs

- **A command uses the wrong Python environment.** From `RS-fMRI+T1/`, activate `.venv` with `. .venv/bin/activate`. Recheck setup with `python support/workflow/00_03_inspect_pipeline.py doctor`.
- **A stage cannot find files.** Pass the same absolute study folder to each stage command. Step 1 reads scan lists and tables under `Step01_selection/1.clinical-data/`. Step 2 reads extracted series under `Step01_selection/3.downloaded-dcm/`. Review the [study-folder guide](../../🔴00-installation/README.md#run) for exact locations.
- **Step 2 cannot find dcm2niix.** Follow the [dcm2niix installation guide](../../🔴00-installation/docs/step2_dcm2niix.md), then check `command -v dcm2niix`.

## Steps 1–3 · Selection, conversion and BIDS

- **A selected Image ID is missing or held.** Check the Step 1 download candidates and extracted series folder. Read the `status` and `reason` columns in `conversion-audit.tsv` at the top of the Step 2 folder. Correct the input and use a fresh destination for a new conversion. See the [Step 2 guide](../../🔴02-dicom-to-nifti/docs/02_00_convert_dicom.md).
## Step 4A · Input preparation

- **A BIDS pair is on hold.** Review the [Step 4A decision](../../🔴04-preprocessing-fMRIPrep/a-preparation/docs/02_08_verify_image_pairs.md#read-the-decision) and `Step04A_preparation_❌fail/pipeline_errors.xlsx`. Check the [phase-encoding evidence](../../🔴04-preprocessing-fMRIPrep/a-preparation/docs/03_00_prepare.md#restore-a-missing-phase-encoding-direction) for the BOLD Image ID.
- **Philips slice timing is missing.** Check the [NFQ match and slice axis](../../🔴04-preprocessing-fMRIPrep/a-preparation/docs/02_05_restore_philips_slice_timing.md) in Step 4A before preprocessing.

## Steps 4B–5 · Preprocessing and denoising

- **A participant folder is missing or changed.** Preserve the participant folders and stage-local execution records. Check the original stage and restore missing outputs from a trusted source before continuing. Use Step 6 for a portable backup.
- **Docker cannot start or an image is missing.** Check `docker info`, the Step 0 pinned image setup and available disk/memory. The image loader verifies the expected digest and `linux/amd64` architecture.
- **MRIQC cohort flags fail due to R packages.** Step 7 cohort flags require R with tidyverse, ggrain, shadowtext, patchwork and `rrobot` exposing `SHASH_out(..., iso_seed=...)`. See [fixed-seed settings](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_01_fixed_seed_settings.md).
- **A session fails in fMRIPrep or XCP-D.** Inspect its execution receipt, crash report and container log. Check the FreeSurfer license, available resources and BIDS inputs before creating a fresh attempt. If TemplateFlow reports missing files, check network access for fMRIPrep or the writable cache path for XCP-D. Do not reuse a working directory after changing scientific settings.

## Steps 6–9 · Merge, review, export and harmonization

- **The merged cohort is marked `storage_only`.** Check for incomplete processing or a historical ZIP without review evidence. [Pack the completed study](../../🔴06-archive-merge/README.md) and merge the selected participant ZIPs into a new cohort. Older indexed sets still require their original supporting files.
- **A participant ZIP already exists.** Keep both versions in separate folders. Supply each path to `verify` and `merge` to combine compatible visits.
- **Step 7 asks for clinical files after a merge.** Supply the [reviewed clinical inputs](../../🔴07-quality-control/docs/06_00_review_cohort.md#clinical-inputs) in the analysis workspace or include them when packing every selected participant.
- **Step 8 cannot export a scan.** Check its imaging decision in `final_qc_master.tsv` and clinical eligibility in `inclusion_audit.tsv`. A changed source or previous export stops a rerun.
- **The final sample-size cascade increases or counts disagree.** Review the cohort preview and finalization receipts, then check the [Step 7 guide](../../🔴07-quality-control/README.md). Pending or held evidence must remain visible and cannot be silently counted as eligible.
- **Harmonization drops a scanner group or participant.** Inspect the Step 9 input audit, site/scanner groups and model-design diagnostics before fitting. Follow the [Step 9 guide](../../🔴09-harmonization/README.md).

For archived Clinica utilities, use the materials explicitly kept under [`legacy/clinica`](../../legacy/clinica/). They are not current stage commands.
