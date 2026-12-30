# Host requirements

## Common setup

Start with [installation and path setup](../../🔴00-installation/README.md), then follow the [study steps](../../README.md#steps-and-commands). See the [protocol index](00_01_protocol_index.md#steps-and-commands) for historical method IDs.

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

## Cross-host comparison

Use the same inputs, source revision, container digests, seed 1123 and analysis profile when comparing computers.

Run the [public example](../reproducibility/00_07_run_examples.md) in separate roots, then compare its numerical outputs. Synthetic CI passes do not establish a full cross-machine imaging baseline.
