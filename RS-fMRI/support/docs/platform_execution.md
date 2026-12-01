# Host requirements and stage commands

## Common setup

Follow [installation and path setup](installation.md). Use the same inputs, source revision, container digests, seed 1123 and analysis profile when comparing computers.

| Task | macOS | Linux | Windows |
|---|---|---|---|
| Four-stage guide | Docker Desktop | Docker Engine or Docker Desktop | Run inside WSL 2 with Docker integration |
| Publish verified imaging results | macOS clone copy | File copy with symbolic links preserved | Same as Linux inside WSL 2 |
| Slurm/Apptainer scripts | Configured cluster required | Configured cluster required | Configured cluster required |
| Managed live-service controller and disk offloader | macOS implementation | Service and volume-check adapters required | Service and volume-check adapters required |

## macOS

Docker uses `linux/amd64` images; Apple Silicon uses emulation. Allow access to external bind-mount paths and provide enough Docker VM memory for the configured containers.

## Linux

Use the same pinned `linux/amd64` images. When the engine is down, the stage asks systemd to start the selected local Docker Engine, rootless Docker, or Docker Desktop service. If your account cannot start the service, have it started before running stage 3. Allow disk space for the derivatives and their published copy.

```sh
python3 --version
docker info --format '{{.OSType}} / {{.Architecture}}'
```

## Windows with WSL 2

Set up WSL 2 and enable Docker Desktop integration for your Linux distribution. Open that distribution's terminal and follow the Linux installation and study commands from there. Keep the clone, Python environment and study folder on the Linux filesystem and use Linux paths for both binding and imaging. The stage uses the Windows Docker Desktop CLI to request startup when `docker.exe` is on the WSL path. [WSL setup](https://learn.microsoft.com/en-us/windows/wsl/setup/environment) · [Docker WSL 2 integration](https://docs.docker.com/desktop/features/wsl/)

## Stage commands

Each link gives the function, outputs and commands; no separate command copy is maintained here.

| Step | Guide |
|---|---|
| <a id="s1"></a>1 | [Obtain ADNI access](../../01-selection/setup_account/README.md) |
| <a id="s2"></a>2 | [Download images and Study Files](../../02-bids/download/README.md) |
| <a id="s3"></a>3 | [Inventory downloaded DICOMs](../../02-bids/organize/README.md) |
| <a id="s3a"></a>3.A | [Check source QC, NFQ and image identity](../../01-selection/source_qc/README.md) |
| <a id="s4"></a>4 | [Convert DICOM to BIDS](../../02-bids/dcm2niix/README.md) |
| <a id="s4b"></a>4.B | [Fill verified Philips SliceTiming](../../02-bids/slice_timing/README.md) |
| <a id="s5ab"></a>5 | [Check converted images and scan parameters](../../02-bids/post_clinica_qc/README.md) |
| <a id="s5c"></a>5.C | [Create MRIQC/fMRIPrep input lists](../../02-bids/validate_handoff/README.md) |
| <a id="s5d"></a>5.D | [Verify an exact EPI–T1 pair](../../02-bids/bids_identity/README.md) |
| <a id="s6"></a>6 | [Measure image quality](../../03-preprocessing/mriqc/README.md) |
| <a id="s7"></a>7 | [Preprocess T1w and BOLD](../../03-preprocessing/fmriprep/README.md) |
| <a id="s7a"></a>7.A | [Run the alternative volume/aCompCor profile](../../03-preprocessing/volume_workflow/README.md) |
| <a id="s7b"></a>7.B | [Run sessionwise MRIQC/fMRIPrep in Docker](../../03-preprocessing/sessionwise_preprocessing/README.md) |
| <a id="s7c"></a>7.C | [Record ANTs registration progress](../../03-preprocessing/ants_iteration_logging/README.md) |
| <a id="s7d"></a>7.D | [Summarize processing time](../../03-preprocessing/processing_timing/README.md) |
| <a id="s8"></a>8 | [Summarize motion and FreeSurfer Euler values](../../06-quality-control/final_qc/README.md) |
| <a id="s8a"></a>8.A | [Check retained low-motion duration](../../06-quality-control/motion_duration_qc/README.md) |
| <a id="s9"></a>9 | [Join imaging and cognitive scores](../../06-quality-control/clinical_imaging_merge/README.md) |
| <a id="s9a"></a>9.A | [Check diagnoses against scan dates](../../06-quality-control/validate_clinical/README.md) |
| <a id="s9b"></a>9.B | [Combine source and clinical eligibility](../../06-quality-control/validate_inclusion/README.md) |
| <a id="s10"></a>10 | [Denoise BOLD and review imaging QC](../../04-postprocessing/xcpd_integrated_qc/README.md) |
| <a id="s11"></a>11 | [Extract BOLD means with a selected atlas](../../04-postprocessing/atlas_bold/README.md) |
| <a id="s12"></a>12 | [Export analysis tables, FC matrices and archive summaries](../../05-export/metrics_summary/README.md) |

## Cross-host comparison

Run the [public example](../reproducibility/README.md) in separate roots, then compare its numerical outputs. Synthetic CI passes do not establish a full cross-machine imaging baseline.
