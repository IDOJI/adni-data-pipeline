# 🟥 Step 0 · Install the pipeline

## 🟩 Purpose

Set up the Python environment and a private study folder.

## 🟩 Input

Install Git and Python 3.11 or 3.12. Use WSL 2 on Windows.

Set `BASE_DIR` to the parent of the repository and the private study folder. For Python 3.12, use `python3.12` below.

<a id="run"></a>

## 🟩 Run

```sh
# 1. Set the common parent directory
BASE_DIR="/path/to/parent"

# 2. Set the repository, study and output folder name
REPO="$BASE_DIR/adni-data-pipeline"
ADNI_WORK_DIR="$BASE_DIR/adni-work"
STEP_NAME="Step00"

# 3. Install the environment and check the study layout
(
  test -d "$REPO/RS-fMRI+T1" || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
) &&
cd "$REPO/RS-fMRI+T1" &&
python3.11 -m venv .venv &&
. .venv/bin/activate &&
python -m pip install -r requirements.txt -r 🔴09-harmonization/code/fc_harmonization/requirements.txt &&
python support/workflow/00_03_inspect_pipeline.py doctor \
  --study "$ADNI_WORK_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME" &&
python 🔴00-installation/code/00_00_check_layout.py &&
mkdir -p "$ADNI_WORK_DIR/collections" "$ADNI_WORK_DIR/metadata" "$ADNI_WORK_DIR/review" \
  "$ADNI_WORK_DIR/LONI_download/clindata" "$ADNI_WORK_DIR/LONI_download/sourcedata"
```

<a id="output"></a>

## 🟩 Output

Check for `RS-fMRI+T1 study directories verified.` and a `Step00/doctor-<commit>.json` report. The Python environment stays in `RS-fMRI+T1/.venv/`.

For the optional Step 3 interface, see [GUI installation](docs/00_01_software.md#optional-step-3-interface).

Install [dcm2niix](docs/00_01_software.md#dcm2niix) for Step 2, [Docker images and a FreeSurfer license](docs/00_01_software.md#docker-images) for Steps 4B–5, and [R packages](docs/00_01_software.md#r-packages) for Step 7.

## 🟩 Next

[Step 1](../🔴01-selection/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
