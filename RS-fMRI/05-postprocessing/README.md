# 🟥 Step 5 · Denoise fMRI and compute connectivity with XCP-D

<a id="input"></a>

## 🟩 Input

Use the same study’s `03-imaging/preprocessed-pairs.json` and the complete `derivatives/fmriprep/` dataset. [Load the XCP-D image](../support/docs/00_03_installation.md#load-xcp-d-when-starting-stage-04) and check the [derivative folder tree](docs/04_00_postprocess.md#input).

<a id="run"></a>

## 🟩 Run

Set the paths below and run the commands in the same terminal. The commands use the Python environment under `$REPO/RS-fMRI`. [Python setup instructions](../support/docs/00_03_installation.md#install-the-python-environment)

- **`REPO`** — the existing local `adni-data-pipeline` folder that contains `RS-fMRI/`.
- **`ADNI_WORK_DIR`** — the private study folder from Step 4. The command finds the fMRIPrep results there through `03-imaging/preprocessed-pairs.json`.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
```

<a id="run-postprocessing"></a>

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/05-postprocessing/code/04_00_postprocess.py" "$ADNI_WORK_DIR"
```

Add `--dry-run` to preview the available resources and job slots.

<a id="results"></a>

## 🟩 Results

`03-imaging/processed-pairs.json` records completed runs. Find denoised BOLD, ROI time series, Pearson FC, ALFF, ReHo and reports in `derivatives/xcp_d/`. The case archive retains each run attempt and its validation records. [Output details](docs/04_01_denoise_and_check_results.md)

## 🟩 Code and guides

[Code](code/) · [Stage guide](docs/04_00_postprocess.md) · [All guides](docs/) · <a id="processing-order"></a>[Processing diagram](docs/04_00_postprocess.md#processing-order)
