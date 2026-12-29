# Configure a manual run

## Paths for a manual run

Use these variables for standalone tools that refer to `DATA` and `RESULTS`. Choose absolute paths without commas or colons. Keep results outside Git, the input folder and the source TemplateFlow cache.

```sh
cd "$REPO/RS-fMRI+T1" && . .venv/bin/activate
export DATA="/absolute/path/to/your/input-folder"
export RESULTS="/absolute/path/to/your/new-results-folder"
export CFG="$RESULTS/pair/verified-config.yaml"
export CASE="$RESULTS/pair/processing"
export RSFMRI_ROOT="$PWD"
export ADNI_PIPELINE="$RSFMRI_ROOT/support/pipeline"
export PYTHONPATH="$ADNI_PIPELINE${PYTHONPATH:+:$PYTHONPATH}"
```

For a new run, create the results folder once with `mkdir -m 700 "$RESULTS"` under a writable parent. To resume, restore the same variables.

- `DATA` holds `license.txt` and a populated `templateflow/` cache. Ordinary BIDS runs read `$DATA/bids/`.
- `CFG` and `CASE` point to the verified ADNI pair.
- On Docker Desktop, share the drives and check the [profile's memory requirements](../../🔴04-preprocessing/b-preprocessing/docs/03_03_choose_fmriprep_profile.md).

## Read a Docker preview

Options before the image name configure Docker. Arguments after it control the application. A preview leaves the data untouched.

| Option | Effect |
|---|---|
| `run`, `create`, `--name`, `--label` | Start or prepare a container and link it to the run record. |
| `--platform linux/amd64`, `@sha256`, `--pull never` | Select the architecture and exact local build. |
| `--mount` or `-v`, `--rm` | Map host paths, protect read-only inputs and keep mounted outputs when the container is removed. |
| `--env` or `-e`, `--entrypoint` | Set paths, seeds, thread limits and the startup program. |
| `--cpus`, `--memory` | Limit one container's CPU and memory. |
| `--nprocs`, `--omp-nthreads`, `--mem-mb` | Set the application's CPU, per-task thread and scheduling budgets. |
| `-w` or `--work-dir`, `--stop-on-first-crash`, `--notrack` | Choose scratch space, stop on error and disable usage reporting. |

Keep scientific settings fixed when reproducing a profile. Use fresh results and work folders when changing the denoising model, output space or censoring threshold.

## Configuration

For utilities that use a private YAML file, start from the [lab example](../../support/config/lab_config.example.yaml). For local Docker batches, use the [batch JSON](../../🔴04-preprocessing/b-preprocessing/docs/03_09_run_local_batch.md).

```sh
mkdir -p "$DATA/config" &&
cp -n support/config/lab_config.example.yaml "$DATA/config/lab.yaml"
```

Edit the data, scratch, container and license paths in `lab.yaml`. Generate a new directory for each configuration.

```sh
python support/workflow/00_03_inspect_pipeline.py prepare-config \
  --lab-config "$DATA/config/lab.yaml" --output-dir "$DATA/config/run-001" &&
export PIPELINE_CONFIG="$DATA/config/run-001/pipeline.yaml" &&
export ADNI_CONFIG="$PIPELINE_CONFIG"
```

[Host requirements](../../🔴04-preprocessing/b-preprocessing/docs/03_00_preprocess.md) · [Seed settings](../../🔴04-preprocessing/b-preprocessing/docs/03_01_fixed_seed_settings.md)
