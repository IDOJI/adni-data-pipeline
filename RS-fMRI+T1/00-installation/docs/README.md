# Manual run details

<a id="paths-for-a-manual-run"></a>

## Paths for a manual run

Set `REPO` to the repository root and activate its Python environment. Edit both data paths. `DATA` is your private input and license/cache folder. `RESULTS` must be a new private folder under an existing writable parent. Use absolute paths without commas or colons. Keep results outside the repository, input tree and source TemplateFlow cache. On Docker Desktop, share the required drives and allocate memory for the selected profile (7.B requests 16 GiB; 7.A requests 24 GiB).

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

Create the output folder once. On resume, reactivate the environment and restore the original values.

```sh
mkdir -m 700 "$RESULTS"
```

Both imaging routes expect `$DATA/license.txt` and a populated `$DATA/templateflow/` cache. `CFG` and `CASE` are used by the verified ADNI route. The ordinary BIDS route reads `$DATA/bids/`. Keep scans, private configurations, derivatives and working files outside Git.

<a id="read-a-docker-preview"></a>

## Read a Docker preview

The stage command invokes the repository runner. Its preview shows the expanded command for the selected case. Before the container image name, options configure Docker. After the image, the program receives inputs, output directory, `participant` analysis level and processing options. In Step 10, the image first checks the selected BOLD and atlas, then passes those options to XCP-D.

| Execution option | How to read it |
|---|---|
| Docker `run` or `create`, `--name`, `--label` | Start a container or prepare it for a separate start. Names and labels connect it to the run record. A dry run only shows the plan. |
| `--platform linux/amd64`, image `@sha256:…`, `--pull never`, `--rm` | Select the architecture and exact build. Where present, `--pull never` uses the installed image and `--rm` removes the exited container. Mounted output and work directories persist. |
| `--mount` or `-v`, `--env` or `-e`, `--entrypoint` | Connect host files to container paths (`readonly` or `:ro` protects input). Environment variables locate TemplateFlow, set seeds and limit numerical threads. An entry point selects the program that starts inside the image. Edit host paths in the private config. |
| Docker `--cpus`, `--memory` | Set the container CPU quota and memory limit. These values apply to one container. |
| Application `--nprocs`, `--omp-nthreads`, `--mem-mb` | Set the workflow CPU budget, threads available to one threaded operation and memory budget for scheduling tasks. With `--omp-nthreads 1`, workflow tasks can still run concurrently. |
| `-w` or `--work-dir`, `--stop-on-first-crash`, `--notrack` | Set the intermediate work directory, stop on the first crash and disable usage reporting. Derivatives go to the separate output mount. |

For a new participant, change input paths and labels in your private configuration. Keep scientific settings when reproducing a published profile. For planned changes to denoising model, output space or censoring threshold, use a fresh results and work directory to compare analyses.

<a id="configuration"></a>

## Configuration

After setting `DATA` and `RESULTS` above, create a private lab configuration:

```sh
mkdir -p "$DATA/config"
cp config/lab_config.example.yaml "$DATA/config/lab.yaml"
```

Edit `lab.yaml` with your data, scratch, container and license paths. Generate a new configuration directory:

```sh
python support/workflow/00_03_inspect_pipeline.py prepare-config \
  --lab-config "$DATA/config/lab.yaml" --output-dir "$DATA/config/run-001"
export PIPELINE_CONFIG="$DATA/config/run-001/pipeline.yaml"
export ADNI_CONFIG="$PIPELINE_CONFIG"
```

This YAML supplies paths to optional utilities. Step 2 and Step 3 read their inputs from your study folder. Local Docker imaging uses the separate [batch JSON](../../04-preprocessing/docs/03_09_run_local_batch.md). See [host requirements](../../04-preprocessing/docs/03_00_preprocess.md) and [seed settings](../../04-preprocessing/docs/03_01_fixed_seed_settings.md).
