# Install software by stage

Use the [Step 0 environment](../README.md#run) and run these commands from `RS-fMRI+T1/`. Steps 1, 3 and 8 use the Python packages already installed there.

## Optional Step 3 interface

The [Pipeline Manager](../../support/gui/README.md) adds a local Step 3 interface and Rich terminal output. Install it in the Step 0 environment.

```sh
if .venv/bin/python -m pip --version >/dev/null 2>&1; then
  .venv/bin/python -m pip install -r support/gui/requirements.txt
else
  uv pip install --python .venv/bin/python -r support/gui/requirements.txt
fi
```

For Rich alone, replace `-r support/gui/requirements.txt` with `rich==14.3.4`. The standard Step 3 command works without either option.

## dcm2niix

Before Step 2, install [dcm2niix](https://github.com/rordenlab/dcm2niix#install) with `brew install dcm2niix` on macOS or `sudo apt install dcm2niix` on Ubuntu. Check that `command -v dcm2niix` prints a path.

## Docker images

1. Start Docker Desktop on macOS or Docker Engine on Linux. Check the [platform instructions](../../support/docs/00_02_platform_execution.md) for Windows and WSL 2.
2. Put your FreeSurfer license in `$ADNI_WORK_DIR/license.txt`.
3. Load the pinned Linux AMD64 images for MRIQC and fMRIPrep (Step 4B) and XCP-D (Step 5).

```sh
docker info &&
.venv/bin/python 🔴00-installation/code/00_01_load_images.py --stage all
```

To load one stage at a time, replace `all` with `step4` for Step 4B or `step5` for Step 5. The loader verifies each image. For a license outside the study folder, see [Step 4B input paths](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_00_preprocess.md#input-paths).

MRIQC and fMRIPrep use TemplateFlow inside their images. They may need network access to download additional files. [Step 5](../../🔴05-postprocessing-XCP-D/docs/04_00_postprocess.md#resources) creates a separate writable cache for XCP-D.

## Export formats

Step 8 writes TSV by default. [BIDS image copies](../../🔴08-export/docs/05_01_load_analysis_outputs.md#eligible-bids-images) use the same Python environment. For Parquet with the Step 9 NumPy version, run `.venv/bin/python -m pip install pyarrow==20.0.0`. For RDS, install R with `Rscript` on `PATH`.

## R packages

Before Step 7, install R with `Rscript` on `PATH`. This command installs packages in the checkout's `.R-library/` and checks that [rrobot](https://cran.r-project.org/package=rrobot) supports `iso_seed`.

```sh
mkdir -p .R-library &&
R_LIBS_USER="$PWD/.R-library" Rscript --vanilla -e '
  packages <- c("tidyverse", "ggrain", "shadowtext", "patchwork", "rrobot")
  install.packages(packages, lib = Sys.getenv("R_LIBS_USER"), repos = "https://cloud.r-project.org")
  stopifnot(all(vapply(packages, requireNamespace, logical(1), quietly = TRUE)),
            "iso_seed" %in% names(formals(rrobot::SHASH_out)))
'
```
