# 🟥 Step 0 · Install the pipeline

## 🟩 Purpose

Prepare the study folder and install the tools for Steps 1–9 before selecting scans.

## 🟩 Input

Install [Git](https://git-scm.com/install/) and [Python 3.11 or 3.12](https://www.python.org/downloads/) with `venv` and `pip`. On Windows, use a [WSL 2 terminal](../support/docs/00_02_platform_execution.md#windows-with-wsl-2).

Set `BASE_DIR` to the parent of the repository and the private study folder. For Python 3.12, use `python3.12` below.

<a id="run"></a>

## 🟩 Run

Create the shared Python environment first. Keep this terminal open for the [installation guides](#installation) below.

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

<a id="installation"></a>

# 🟥 Installation

For a full study, follow the [complete setup](docs/00_01_software.md) now. For a shorter workflow, use the guides below through your last step. Run their commands from `RS-fMRI+T1/` with the paths from [Run](#run).

## 🟩 Step 1

- [Select resting-state fMRI and T1w scans](../🔴01-selection/README.md)
- Scan selection reads IDA and QC tables with the shared Python environment.
  - [Python environment](docs/step1_python.md) · Installed above.

## 🟩 Step 2

- [Convert DICOM to NIfTI](../🔴02-dicom-to-nifti/README.md)
- Install the converter that writes NIfTI images and JSON sidecars.
  - [dcm2niix](docs/step2_dcm2niix.md)

## 🟩 Step 3

- [Build BIDS](../🔴03-bids/README.md)
- The shared Python environment copies images and adds study metadata.
  - [Python and optional Rich terminal output](docs/step3_python.md)

## 🟩 Step 4

- [Preprocess fMRI](../🔴04-preprocessing-fMRIPrep/README.md)
- [Step 4A · Prepare inputs](../🔴04-preprocessing-fMRIPrep/a-preparation/README.md) uses the shared Python packages to check image pairs.
  - [NiBabel and NumPy](docs/step4a_python.md) · Installed above.
- [Step 4B · Run MRIQC and fMRIPrep](../🔴04-preprocessing-fMRIPrep/b-preprocessing/README.md) needs Docker, a license file and two images.
  - [Docker](docs/step4b_docker.md)
  - [FreeSurfer license](docs/step4b_freesurfer.md)
  - [MRIQC and fMRIPrep images](docs/step4b_mriqc_fmriprep.md)

## 🟩 Step 5

- [Denoise fMRI and compute connectivity](../🔴05-postprocessing-XCP-D/README.md)
- Reuse Docker and the FreeSurfer license from Step 4B. Load the postprocessing image.
  - [XCP-D](docs/step5_xcpd.md)

## 🟩 Step 6

- [Archive and merge batches](../🔴06-archive-merge/README.md)
- The shared Python environment handles participant ZIPs and the processing workbook.
  - [Python and openpyxl](docs/step6_python.md) · Installed above.

## 🟩 Step 7

- [Review imaging and clinical eligibility](../🔴07-quality-control/README.md)
- Install R and its packages to calculate cohort MRIQC flags.
  - [R and Rscript](docs/step7_r.md)
  - [tidyverse, ggrain, shadowtext, patchwork and rrobot](docs/step7_r_packages.md)

## 🟩 Step 8

- [Export eligible scans and results](../🔴08-export/README.md)
- The shared Python environment handles TSV and BIDS exports. Choose extra tools by format.
  - [PyArrow for Parquet](docs/step8_pyarrow.md) · Optional.
  - [Rscript for RDS](docs/step8_rds.md) · Reuse R from Step 7.

## 🟩 Step 9

- [Harmonize connectivity with ComBat](../🔴09-harmonization/README.md)
- The shared Python environment includes the pinned packages for scanner adjustment.
  - [neuroCombat](docs/step9_neurocombat.md) · Installed above.

## 🟩 Next

[Step 1](../🔴01-selection/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
