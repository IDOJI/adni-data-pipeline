# 🟥 Step 0 · Install the pipeline

Install Python dependencies once per checkout. Keep study data outside the repository. The [software table](#stage-software) lists what you need for each step.

## Get the repository

Install Git and Python 3.11 or 3.12. Windows users need a WSL 2 terminal. Clone once, or set `REPO` to an existing checkout that contains `RS-fMRI+T1/`.

```sh
git clone https://github.com/IDOJI/adni-data-pipeline.git "$HOME/adni-data-pipeline"
export REPO="$HOME/adni-data-pipeline"
```

For an existing checkout, set `REPO` to its repository root. For example, from that root run `export REPO="$PWD"`. Do not clone again.

<a id="install-the-python-environment"></a>

## Install the Python environment

Run from a new terminal with `REPO` set. This creates a checkout-local virtual environment, installs the core and Step 8 requirements, and checks the pipeline setup.

```sh
cd "$REPO/RS-fMRI+T1" &&
python3 -m venv .venv &&
. .venv/bin/activate &&
python -m pip install --upgrade pip &&
python -m pip install -r requirements.txt -r 08-harmonization/code/fc_harmonization/requirements.txt &&
python support/workflow/00_03_inspect_pipeline.py doctor
```

In a later terminal, set `REPO` again and activate with `cd "$REPO/RS-fMRI+T1" && . .venv/bin/activate`. Use this same environment for the numbered commands. The repository's core Python workflow does not need a submodule checkout.

## Prepare the private study folder

Set `ADNI_WORK_DIR` once in each terminal. Change the default path if needed.

```sh
export ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
mkdir -p "$ADNI_WORK_DIR/collections" \
  "$ADNI_WORK_DIR/LONI_download/clindata" \
  "$ADNI_WORK_DIR/LONI_download/sourcedata" \
  "$ADNI_WORK_DIR/metadata" "$ADNI_WORK_DIR/review"
```

Keep a valid FreeSurfer license at `$ADNI_WORK_DIR/license.txt` and a populated TemplateFlow cache at `$ADNI_WORK_DIR/templateflow/` for Step 4. An empty cache cannot support an offline run. [Study folder by stage](../support/docs/00_18_study_folder_by_stage.md)

<a id="stage-software"></a>

## Install software by step

| Step | Install or prepare |
|---|---|
| 1 · Select scans | Prepare the ADNI scan lists and source quality tables. |
| 2 · Convert DICOM | Install [dcm2niix](https://github.com/rordenlab/dcm2niix#install), then check `command -v dcm2niix`. Use `brew install dcm2niix` on macOS or `sudo apt install dcm2niix` on Ubuntu. |
| 3 · Build BIDS | Python environment above. |
| 4 · Preprocess | Docker Desktop (macOS) or Docker Engine (Linux), license, populated TemplateFlow cache and the pinned MRIQC/fMRIPrep images below. |
| 5 · Denoise | Pinned XCP-D image. Load it now or when beginning Step 5. |
| 6 · Export | TSV needs no extra package. For Parquet, run `python -m pip install pyarrow`. For RDS, install R with `Rscript` on `PATH`. |
| 7 · Review cohort | Install R with `Rscript`, then [install the cohort QC packages](#install-r-packages-for-step-7). |
| 8 · Harmonize | Python requirements were installed above. |

When Docker is installed, start it and verify `docker info` succeeds. The loader verifies the pinned Linux AMD64 images. On Docker Desktop, allow enough memory for the profile selected in Step 4. [Step 4 image loading](#load-the-stage-04-preprocessing-images) · [Step 5 image loading](#load-xcp-d-when-starting-step-5).

## Check the checkout layout

Check all nine folders from `RS-fMRI+T1/`. This command only reads the checkout.

```sh
python 00-installation/code/00_00_check_layout.py
```

<a id="load-the-stage-04-preprocessing-images"></a>

## Load Step 4 preprocessing images

After Docker is running, load and verify the pinned MRIQC and fMRIPrep images. This downloads large images and is needed before Step 4. Run from `RS-fMRI+T1/` with the Python environment active.

```sh
python 00-installation/code/00_01_load_images.py --stage step4
```

## Load XCP-D when starting Step 5

Run this now or when beginning Step 5. Run from `RS-fMRI+T1/` with Docker running and the Python environment active.

```sh
python 00-installation/code/00_01_load_images.py --stage step5
```

For the full container command preview, resource options, and private lab configuration workflow, see [manual-run details](docs/README.md#paths-for-a-manual-run), [Docker preview](docs/README.md#read-a-docker-preview) and [configuration](docs/README.md#configuration).

<a id="install-r-packages-for-step-7"></a>

## Install R packages for Step 7

Run from `RS-fMRI+T1/`. These packages go into `.R-library/`, which the cohort command reads automatically. Check that [`rrobot`](https://cran.r-project.org/package=rrobot) supports `iso_seed` for reproducible outlier detection.

```sh
mkdir -p .R-library &&
R_LIBS_USER="$PWD/.R-library" Rscript --vanilla -e '
  packages <- c("tidyverse", "ggrain", "shadowtext", "patchwork", "rrobot")
  install.packages(packages, lib = Sys.getenv("R_LIBS_USER"), repos = "https://cloud.r-project.org")
  stopifnot(all(vapply(packages, requireNamespace, logical(1), quietly = TRUE)),
            "iso_seed" %in% names(formals(rrobot::SHASH_out)))
'
```

## Next step

[Step 1](../01-selection/README.md)

# 🟥 References

[Code](code/) · [Additional setup notes](docs/)
