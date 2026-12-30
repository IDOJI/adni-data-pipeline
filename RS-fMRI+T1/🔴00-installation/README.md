# 🟥 Step 0 · Install the pipeline

## 🟩 Purpose

Prepare the study folder and install the tools for Steps 1–9 before selecting scans.

## 🟩 Input

Install [Git](https://git-scm.com/install/) and [Python 3.11 or 3.12](https://www.python.org/downloads/) with `venv` and `pip`. On Windows, use a [WSL 2 terminal](../support/docs/00_02_platform_execution.md#windows-with-wsl-2).

For Python 3.12, use `python3.12` below.

<a id="run"></a>

## 🟩 Run

- `REPO` — The full path to the [IDOJI/adni-data-pipeline](https://github.com/IDOJI/adni-data-pipeline) repository, including the folder name. For example, `REPO="$HOME/Research/adni-data-pipeline"` clones the repository there if the folder is missing or empty. You can also use an existing clone.
- `ADNI_WORK_DIR` — The full path to your private study folder outside the repository. This folder holds your ADNI data and pipeline results.
- `STEP_NAME` — The name of the folder inside `ADNI_WORK_DIR` for the installation report. The default is `Step00_installation`, so the report goes in `$ADNI_WORK_DIR/Step00_installation/`.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step00_installation"

if [ -e "$REPO/.git" ] && [ -d "$REPO/RS-fMRI+T1" ]; then
  printf 'Using existing repository at %s\n' "$REPO"
else
  git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
fi &&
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

Check for `RS-fMRI+T1 study directories verified.` and a `Step00_installation/doctor-<commit>.json` report. The Python environment stays in `RS-fMRI+T1/.venv/`.

<a id="installation"></a>

# 🟥 Installation

[Full installation](docs/00_01_software.md) · Run the commands from `RS-fMRI+T1/` with the paths from [Run](#run).

- [🟩 Step 1](../🔴01-selection/README.md)
  - [Python environment](docs/step1_python.md)
- [🟩 Step 2](../🔴02-dicom-to-nifti/README.md)
  - [dcm2niix](docs/step2_dcm2niix.md)
- [🟩 Step 3](../🔴03-bids/README.md)
  - [Python and optional Rich output](docs/step3_python.md)
- [🟩 Step 4](../🔴04-preprocessing-fMRIPrep/README.md)
  - [🟩 Step 4A](../🔴04-preprocessing-fMRIPrep/a-preparation/README.md)
    - [NiBabel and NumPy](docs/step4a_python.md)
  - [🟩 Step 4B](../🔴04-preprocessing-fMRIPrep/b-preprocessing/README.md)
    - [Docker](docs/step4b_docker.md)
    - [FreeSurfer license](docs/step4b_freesurfer.md)
    - [MRIQC and fMRIPrep images](docs/step4b_mriqc_fmriprep.md)
- [🟩 Step 5](../🔴05-postprocessing-XCP-D/README.md)
  - [XCP-D](docs/step5_xcpd.md)
- [🟩 Step 6](../🔴06-archive-merge/README.md)
  - [Python and openpyxl](docs/step6_python.md)
- [🟩 Step 7](../🔴07-quality-control/README.md)
  - [R and Rscript](docs/step7_r.md)
  - [R packages](docs/step7_r_packages.md)
- [🟩 Step 8](../🔴08-export/README.md)
  - [PyArrow for Parquet](docs/step8_pyarrow.md)
  - [Rscript for RDS](docs/step8_rds.md)
- [🟩 Step 9](../🔴09-harmonization/README.md)
  - [neuroCombat](docs/step9_neurocombat.md)

## 🟩 Next

[Step 1](../🔴01-selection/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
