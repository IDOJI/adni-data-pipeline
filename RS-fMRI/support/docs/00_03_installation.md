# Setup

Use Git and Python 3.11 or 3.12. On Windows, use a WSL 2 terminal. [Platform notes](00_02_platform_execution.md) · [Synthetic quick start](../../../README.md#quick-start)

## Locate the local repository

For a new checkout, clone the code once. The core imaging workflow needs no submodule initialization.

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
```

For an existing checkout, skip cloning. Set `REPO` to the folder containing `RS-fMRI/`. For example, from the repository root run `REPO="$PWD"`.

## Install the Python environment

Run once per local checkout, in the terminal where you set `REPO`.

```sh
cd "$REPO/RS-fMRI" &&
python3 -m venv .venv &&
. .venv/bin/activate &&
python support/00_00_setup.py &&
python -m pip install -r requirements.txt -r 08-harmonization/code/fc_harmonization/requirements.txt &&
python support/workflow/00_03_inspect_pipeline.py doctor
```

To return to an installed environment, run `cd "$REPO/RS-fMRI" && . .venv/bin/activate` in the new terminal after setting `REPO`. You can now run the [offline examples](../reproducibility/00_07_run_examples.md) or [set up your private study](00_04_setup.md).

For an existing study, update the checkout in place and keep the absolute study path used by its execution records. The [Step 2](../../02-dicom-to-nifti/README.md#run) and [Step 3](../../03-bids/README.md#run) commands automatically restore their missing module links. For other steps and historical commands, run `python3 support/00_00_setup.py` once from `RS-fMRI/` after updating. If setup reports a conflict, move the named file or folder to a safe location before retrying.

Install updated Python dependencies in the checkout's environment after updating. Run `python -m pip install -r requirements.txt -r 08-harmonization/code/fc_harmonization/requirements.txt` from `RS-fMRI/` with its environment activated.

Use the [optional Clinica review setup](../../03-bids/docs/02_09_review_historical_clinica.md) for existing Clinica exports.

## Stage software

| Step | Additional requirements |
|---|---|
| 1 and 3 · Selection and BIDS from NIfTI | Python environment above |
| 2 · DICOM conversion | [dcm2niix](https://github.com/rordenlab/dcm2niix#install) via `brew install dcm2niix` (macOS) or `sudo apt install dcm2niix` (Ubuntu). Check `command -v dcm2niix`. |
| 4 · MRIQC and fMRIPrep | Docker Desktop (macOS) or Docker Engine (Linux), [pinned images](#load-the-stage-04-preprocessing-images), a FreeSurfer license and a populated TemplateFlow cache |
| 5 · Denoising | [Load the pinned XCP-D image](#load-xcp-d-when-starting-stage-04) |
| 6 · Export | Default TSV uses the study environment. For Parquet, run `python -m pip install pyarrow`. RDS requires Rscript. |
| 7 · Cohort review | Rscript, tidyverse, ggrain, shadowtext, patchwork and rrobot with `iso_seed` support for [cohort flags](../../04-preprocessing/docs/03_02_measure_image_quality.md). Install Plotly for optional clinical visit plots with `python -m pip install plotly`. |
| 8 · Harmonization | The harmonization requirements installed above |

For the [eight study steps](../../README.md#steps-and-commands), keep `license.txt` and `templateflow/` inside the private study folder or supply the paths with `--license` and `--templateflow` in Step 4. Use a cache populated for your imaging profile. An empty folder will stop preprocessing. The `DATA` and `RESULTS` variables below apply only to manual protocol commands.

## Paths for a manual run

With `REPO` set, activate the checkout’s environment and edit the two data paths. `DATA` holds your own input; `RESULTS` is a new private folder under an existing writable parent. Use absolute paths without commas or colons. Keep the results outside the repository, input tree and source TemplateFlow cache. On Docker Desktop share the drives and allocate memory for the selected profile (7.B requests 16 GiB, 7.A requests 24 GiB).

```sh
cd "$REPO/RS-fMRI" && . .venv/bin/activate
export DATA="/absolute/path/to/your/input-folder"
export RESULTS="/absolute/path/to/your/new-results-folder"
export CFG="$RESULTS/pair/verified-config.yaml"
export CASE="$RESULTS/pair/processing"
export RSFMRI_ROOT="$PWD"
export ADNI_PIPELINE="$RSFMRI_ROOT/support/pipeline"
export PYTHONPATH="$ADNI_PIPELINE${PYTHONPATH:+:$PYTHONPATH}"
```

Create the output folder once. On resuming, reactivate the environment and repeat only the exports above with the original values.

```sh
mkdir -m 700 "$RESULTS"
```

Both imaging routes expect your `$DATA/license.txt` and a resident `$DATA/templateflow/` cache. `CFG` and `CASE` are used by the verified ADNI route. The ordinary BIDS route reads `$DATA/bids/`. Keep original scans, private configurations, derivatives and working directories outside Git.

<a id="load-the-stage-04-preprocessing-images"></a>

## Load the Step 4 preprocessing images

Load the pinned Docker images once. This block reads their digests from the repository. It adds the version tags needed by the session runner and stops if an existing tag points at another image. These are large downloads.

```sh
cd "$REPO/RS-fMRI" && .venv/bin/python - <<'PY'
import json, subprocess
from pathlib import Path
batch = json.loads(Path("04-preprocessing/code/sessionwise_preprocessing/local_batch.seeded.example.json").read_text())
for reference in batch["pinned_images"].values():
    subprocess.run(["docker", "pull", "--platform", "linux/amd64", reference], check=True)
for stage, reference in batch["pinned_images"].items():
    tag = batch["preprocessing_template"]["images"][stage]
    inspect = subprocess.run(["docker", "image", "inspect", tag], capture_output=True, text=True)
    if inspect.returncode:
        subprocess.run(["docker", "tag", reference, tag], check=True)
    item = json.loads(subprocess.check_output(["docker", "image", "inspect", tag], text=True))[0]
    resolved = next((d for d in item["RepoDigests"] if d.split("@")[0] == reference.split("@")[0]), None)
    if resolved != reference or (item["Os"], item["Architecture"]) != ("linux", "amd64"):
        raise SystemExit(f"Check the local image for {tag} before processing")
    print(stage, resolved)
PY
```

<a id="load-xcp-d-when-starting-stage-04"></a>

## Load XCP-D for Step 5

```sh
cd "$REPO/RS-fMRI" && .venv/bin/python - <<'PYTHON'
import json
from pathlib import Path
import subprocess

profile = json.loads(Path("05-postprocessing/code/xcpd_linc.seeded.example.json").read_text())
subprocess.run(["docker", "pull", "--platform", "linux/amd64", profile["image"]], check=True)
PYTHON
```

## Read a Docker preview

The stage command you paste invokes the repository's runner. Its preview shows the longer command for your selected case. Before the container image name, the options configure Docker. After the image, the program receives its inputs, output directory, `participant` analysis level and processing options. In Step 10 the image first runs a small Python check of the selected BOLD and atlas, then passes those options to XCP-D.

| Execution option | How to read it |
|---|---|
| Docker `run` or `create`, `--name`, `--label` | Start a container or prepare it for a separate start. Names and labels tie it to the run record. A dry run only shows the plan. |
| `--platform linux/amd64`, image `@sha256:…`, `--pull never`, `--rm` | Select the image architecture and exact build. Where present, `--pull never` uses the installed image and `--rm` removes the exited container. Mounted output and work directories persist. |
| `--mount` or `-v`, `--env` or `-e`, `--entrypoint` | Connect host files to container paths (`readonly` or `:ro` protects input). Environment variables locate TemplateFlow, set seeds and limit numerical threads. An entry point selects the program that starts inside the image. Edit host paths in the private config. |
| Docker `--cpus`, `--memory` | Set the container's CPU quota and memory limit. These values apply to one container. |
| Application `--nprocs`, `--omp-nthreads`, `--mem-mb` | Set the workflow CPU budget, threads available to an individual threaded operation, and memory budget for scheduling tasks. With `--omp-nthreads 1`, independent workflow tasks can still run concurrently. |
| `-w` or `--work-dir`, `--stop-on-first-crash`, `--notrack` | Set the intermediate work directory, stop the workflow on its first crash, and disable usage reporting. The derivatives go to the separate output mount. |

For a new participant, change the input paths and labels in your private configuration. To reproduce a published profile, keep its scientific settings. For a planned change in denoising model, output space or censoring threshold, use a fresh results and work directory so that the two analyses can be compared.

## Configuration

After setting `DATA` and `RESULTS` above, make your private lab configuration:

```sh
mkdir -p "$DATA/config"
cp config/lab_config.example.yaml "$DATA/config/lab.yaml"
```

Edit `lab.yaml` with your data/scratch/container/license paths. Then generate a new configuration directory:

```sh
python support/workflow/00_03_inspect_pipeline.py prepare-config \
  --lab-config "$DATA/config/lab.yaml" --output-dir "$DATA/config/run-001"
export PIPELINE_CONFIG="$DATA/config/run-001/pipeline.yaml"
export ADNI_CONFIG="$PIPELINE_CONFIG"
```

This YAML supplies paths to the optional utilities. The Step 2 and Step 3 conversion commands read their inputs from your study folder. Local Docker imaging uses the separate [batch JSON](../../04-preprocessing/docs/03_09_run_local_batch.md). See [host requirements](00_02_platform_execution.md) and [seed settings](../../04-preprocessing/docs/03_01_fixed_seed_settings.md).
