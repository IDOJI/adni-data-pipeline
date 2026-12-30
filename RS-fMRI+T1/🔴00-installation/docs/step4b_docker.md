# 🟥 Steps 4B and 5 · Docker

## 🟩 Install Docker

Use the same Docker installation for MRIQC, fMRIPrep and XCP-D.

- macOS — install [Docker Desktop](https://docs.docker.com/desktop/setup/install/mac-install/) for your processor and start it. Apple Silicon runs the pipeline's `linux/amd64` images through emulation.
- Linux — install [Docker Engine](https://docs.docker.com/engine/install/) for your distribution and start the service.
- Windows — install [Docker Desktop with WSL 2](https://docs.docker.com/desktop/features/wsl/), enable integration for your distribution and work in its Linux terminal.

## 🟩 Check the connection

```sh
docker info --format '{{.OSType}} / {{.Architecture}}'
```

Check that the server reports `linux`. See the [host requirements](../../support/docs/00_02_platform_execution.md) for file sharing and memory settings. Then [load all three images](00_01_software.md#load-all-three-images) or select [Step 4B](step4b_mriqc_fmriprep.md) or [Step 5](step5_xcpd.md).
