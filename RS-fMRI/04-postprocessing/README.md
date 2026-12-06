# 🟥 04 · Denoise fMRI and compute connectivity with XCP-D

<a id="input"></a>

## 🟩 Input

Use the same study’s `03-imaging/preprocessed-pairs.json` and the complete `derivatives/fmriprep/` dataset. [Load the XCP-D image](../support/docs/00_03_installation.md#load-xcp-d-when-starting-stage-04) and check the [derivative folder tree](docs/04_00_postprocess.md#input).

<a id="run"></a>

## 🟩 Run

Set `REPO` and `ADNI_WORK_DIR` to your local paths and run the blocks in the same terminal. On a new checkout, [install the Python environment](../support/docs/00_03_installation.md#install-the-python-environment) after cloning.

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
BIDS="$ADNI_WORK_DIR/bids"
RSFMRI="$REPO/RS-fMRI"
[ -e "$REPO/.git" ] || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
```

<a id="run-postprocessing"></a>

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/04-postprocessing/code/04_00_postprocess.py" "$BIDS"
```

Add `--dry-run` to preview the available resources and job slots.

<a id="results"></a>

## 🟩 Results

`03-imaging/processed-pairs.json` records completed runs. Find denoised BOLD, ROI time series, Pearson FC, ALFF, ReHo and reports in `derivatives/xcp_d/`. The case archive retains each run attempt and its validation records. [Output details](docs/04_01_denoise_and_check_results.md)

## 🟩 Code and guides

[Code](code/) · [Stage guide](docs/04_00_postprocess.md) · [All guides](docs/) · <a id="processing-order"></a>[Processing diagram](docs/04_00_postprocess.md#processing-order)
