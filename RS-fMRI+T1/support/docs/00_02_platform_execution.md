# Host requirements and stage commands

## Common setup

Follow [installation and path setup](../../🔴00-installation/README.md). Use the same inputs, source revision, container digests, seed 1123 and analysis profile when comparing computers.

| Task | macOS | Linux | Windows |
|---|---|---|---|
| Imaging Steps 4B–5 | Docker Desktop | Docker Engine or Docker Desktop | Run inside WSL 2 with Docker integration |
| Publish verified imaging results | macOS clone copy | File copy with symbolic links preserved | Same as Linux inside WSL 2 |
| Slurm/Apptainer scripts | Configured cluster required | Configured cluster required | Configured cluster required |
| Managed live-service controller and disk offloader | macOS implementation | Service and volume-check adapters required | Service and volume-check adapters required |

## macOS

Docker uses `linux/amd64` images; Apple Silicon uses emulation. Allow access to external bind-mount paths and provide enough Docker VM memory for the configured containers.

## Linux

Use the same pinned `linux/amd64` images. When the engine is down, the stage asks systemd to start the selected local Docker Engine, rootless Docker, or Docker Desktop service. If your account cannot start the service, have it started before running Step 4B. Allow disk space for the derivatives and their published copy.

```sh
python3 --version
docker info --format '{{.OSType}} / {{.Architecture}}'
```

## Windows with WSL 2

Set up WSL 2 and enable Docker Desktop integration for your Linux distribution. Open that distribution's terminal and follow the Linux installation and study commands from there. Keep the clone, Python environment and study folder on the Linux filesystem and use Linux paths for both binding and imaging. The stage uses the Windows Docker Desktop CLI to request startup when `docker.exe` is on the WSL path. [WSL setup](https://learn.microsoft.com/en-us/windows/wsl/setup/environment) · [Docker WSL 2 integration](https://docs.docker.com/desktop/features/wsl/)

## Stage commands

Follow the [study steps](../../README.md#steps-and-commands) for execution. The reference below uses historical method IDs.

| Method ID | Guide |
|---|---|
| 0 | [Install the repository, Python environment and stage software](../../🔴00-installation/README.md) |
| <a id="s1"></a>1 | [Select scans and review source evidence](../../🔴01-selection/README.md) · [code index](../../🔴01-selection/code/README.md) |
| <a id="s2"></a>2 | [Download images and Study Files](../../🔴02-dicom-to-nifti/docs/02_02_download_images.md) |
| <a id="s3"></a>3 | [Inventory downloaded DICOMs](../../🔴02-dicom-to-nifti/docs/02_02_download_images.md#inventory-a-batch) |
| <a id="s3a"></a>3.A | [Check source QC, NFQ and image identity](../../🔴01-selection/docs/01_02_check_source_quality.md) |
| <a id="s4"></a>4 | [Convert DICOM to NIfTI](../../🔴02-dicom-to-nifti/README.md) → [Build BIDS](../../🔴03-bids/README.md) · [Step 3 code index](../../🔴03-bids/code/README.md) |
| <a id="s4b"></a>4.B | [Fill verified Philips SliceTiming](../../🔴04-preprocessing-fMRIPrep/a-preparation/docs/02_05_restore_philips_slice_timing.md) |
| <a id="s5ab"></a>5 · historical | [Archived Clinica conversion review](../../legacy/clinica/docs/02_06_review_clinica_conversion.md) |
| <a id="s5c"></a>5.C | [Create MRIQC/fMRIPrep input lists](../../🔴04-preprocessing-fMRIPrep/a-preparation/docs/02_07_validate_session_lists.md) |
| <a id="s5d"></a>5.D | [Step 4A · Prepare and verify each EPI–T1w pair](../../🔴04-preprocessing-fMRIPrep/a-preparation/README.md) |
| <a id="s6"></a>6 | [Step 4B · Measure image quality](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_02_measure_image_quality.md) |
| <a id="s7"></a>7 | [Preprocess T1w and BOLD](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_03_choose_fmriprep_profile.md) |
| <a id="s7a"></a>7.A | [Run the alternative volume/aCompCor profile](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_06_run_volume_profile.md) |
| <a id="s7b"></a>7.B | [Run sessionwise MRIQC/fMRIPrep in Docker](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_04_process_sessionwise.md) |
| <a id="s7c"></a>7.C | [Record ANTs registration progress](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_05_log_ants_iterations.md) |
| <a id="s7d"></a>7.D | [Summarize processing time](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_10_summarize_processing_times.md) |
| <a id="s8"></a>8 | [Summarize motion and FreeSurfer Euler values](../../🔴07-quality-control/docs/06_02_review_imaging_quality.md) |
| <a id="s8a"></a>8.A | [Check retained low-motion duration](../../🔴07-quality-control/docs/06_01_check_retained_duration.md) |
| <a id="s9"></a>9 | [Join imaging and cognitive scores](../../🔴07-quality-control/docs/06_03_link_clinical_scores.md) |
| <a id="s9a"></a>9.A | [Check diagnoses against scan dates](../../🔴07-quality-control/docs/06_04_validate_clinical_matches.md) |
| <a id="s9b"></a>9.B | [Combine source and clinical eligibility](../../🔴07-quality-control/docs/06_05_audit_eligibility.md) |
| <a id="s10"></a>10 | [Denoise BOLD and review imaging QC](../../🔴05-postprocessing-XCP-D/docs/04_01_denoise_and_check_results.md) |
| <a id="s11"></a>11 | [Extract BOLD means with a selected atlas](../../🔴05-postprocessing-XCP-D/docs/04_06_extract_regional_timeseries.md) |
| <a id="s12"></a>12 | [Export analysis tables, FC matrices and archive summaries](../../🔴08-export/docs/05_01_load_analysis_outputs.md) |

## Cross-host comparison

Run the [public example](../reproducibility/00_07_run_examples.md) in separate roots, then compare its numerical outputs. Synthetic CI passes do not establish a full cross-machine imaging baseline.
