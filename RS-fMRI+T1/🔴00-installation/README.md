# 🟥 Step 0 · Install the pipeline

## 🟩 Purpose

Set up the Python environment and a private study folder.

## 🟩 Input

Install Git and Python 3.11 or 3.12. Use WSL 2 on Windows.

Keep the defaults or set absolute paths for the checkout and a separate study folder. For Python 3.12, use `python3.12` below.

<a id="run"></a>

## 🟩 Run

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
(
  test -d "$REPO/RS-fMRI+T1" || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
) &&
cd "$REPO/RS-fMRI+T1" &&
python3.11 -m venv .venv &&
. .venv/bin/activate &&
python -m pip install -r requirements.txt -r 🔴08-harmonization/code/fc_harmonization/requirements.txt &&
python support/workflow/00_03_inspect_pipeline.py doctor &&
python 🔴00-installation/code/00_00_check_layout.py &&
mkdir -p "$ADNI_WORK_DIR/collections" "$ADNI_WORK_DIR/metadata" "$ADNI_WORK_DIR/review" \
  "$ADNI_WORK_DIR/LONI_download/clindata" "$ADNI_WORK_DIR/LONI_download/sourcedata"
```

<a id="output"></a>

## 🟩 Output

Check for `RS-fMRI+T1 study directories verified.` and the `collections/` folder in `$ADNI_WORK_DIR`.

Install [dcm2niix](docs/00_01_software.md#dcm2niix) for Step 2, [Docker images and a FreeSurfer license](docs/00_01_software.md#docker-images) for Steps 4B–5, and [R packages](docs/00_01_software.md#r-packages) for Step 7.

## 🟩 Next

[Step 1](../🔴01-selection/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
