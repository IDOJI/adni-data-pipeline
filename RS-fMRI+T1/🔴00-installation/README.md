# 🟥 Step 0 · Set up the environment

## 🟩 Purpose

Prepare the study folder and install the tools for Steps 1–9 before selecting scans.

## 🟩 Input

Install [Git](https://git-scm.com/install/) and [Python 3.11 or 3.12](https://www.python.org/downloads/) with `venv` and `pip`. On Windows, use a [WSL 2 terminal](../support/docs/00_02_platform_execution.md#windows-with-wsl-2).

For Python 3.12, use `python3.12` below.

<a id="run"></a>

## 🟩 Run 💝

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

The pipeline uses Python and its installed packages from `$REPO/RS-fMRI+T1/.venv/`. When the terminal prints `RS-fMRI+T1 study directories verified.`, it has checked the `code/`, `docs/` and `README.md` paths for Steps 0–9 in the repository.

In `$ADNI_WORK_DIR`, look for `Step00_installation/doctor-<commit>.json`. This report lists the stages and summarizes the source code checks. The filename includes the Git commit ID of the version checked. If you changed `STEP_NAME`, look in that folder instead of `Step00_installation/`.

The last command creates the input folders so each step can find its files at a predictable path. **Before Step 1, put your CSV files in `collections/` and `LONI_download/clindata/`.** Step 1 uses these scan lists and quality tables to decide which images to download.

| Step | Folder in `$ADNI_WORK_DIR` | What goes there |
| --- | --- | --- |
| **0** | `Step00_installation/` | The pipeline saves the installation report. |
| **0–9** | `metadata/` | The pipeline tracks step folders in `step-folders.json` and saves the scan pairs from Step 1 in `bids_session_mapping.tsv`. |
| **1** | `collections/` | Save the IDA scan lists as `EPI.csv` and `T1.csv`. |
| **1** | `LONI_download/clindata/` | Save the ADNI quality tables, including `MRIQC.csv` and `NFQ.csv`. |
| **2** | `LONI_download/sourcedata/` | Extract the DICOM images selected in Step 1. |
| **7** | `LONI_download/clindata/` | Add the clinical tables `DXSUM.csv` and `PTDEMOG.csv`. |
| **7** | `review/` | Save your findings on missing slice timing in `confirmed-st-absence.csv`. |
| **9** | `review/` | Save the reviewed scanner labels in `scanners.tsv`. |

<a id="installation"></a>

# 🟥 Installation

Follow the guides below in order. Run the commands from `RS-fMRI+T1/` with the paths from [Run](#run).

For manual runs, [configure paths and inspect Docker commands](docs/00_02_manual_setup.md).

- [🟩 Step 1 · Selection](../🔴01-selection/README.md)
  - [Check the Python environment](docs/step1_python.md)
- [🟩 Step 2 · DICOM to NIfTI](../🔴02-dicom-to-nifti/README.md)
  - [dcm2niix](docs/step2_dcm2niix.md)
- [🟩 Step 3 · BIDS](../🔴03-bids/README.md)
  - [Python and optional Rich output](docs/step3_python.md)
- [🟩 Step 4 · fMRIPrep preprocessing](../🔴04-preprocessing-fMRIPrep/README.md)
  - [🟨 Step 4A · Preparation](../🔴04-preprocessing-fMRIPrep/a-preparation/README.md)
    - [Check NiBabel and NumPy](docs/step4a_python.md)
  - [🟨 Step 4B · MRIQC and fMRIPrep](../🔴04-preprocessing-fMRIPrep/b-preprocessing/README.md)
    - [Docker](docs/step4b_docker.md)
    - [FreeSurfer license](docs/step4b_freesurfer.md)
    - [MRIQC and fMRIPrep images](docs/step4b_mriqc_fmriprep.md)
- [🟩 Step 5 · XCP-D postprocessing](../🔴05-postprocessing-XCP-D/README.md)
  - [XCP-D](docs/step5_xcpd.md)
- [🟩 Step 6 · Archive and merge](../🔴06-archive-merge/README.md)
  - [Check Python and openpyxl](docs/step6_python.md)
- [🟩 Step 7 · Quality control](../🔴07-quality-control/README.md)
  - [R and Rscript for QC and Step 8 RDS exports](docs/step7_r.md)
  - [R packages](docs/step7_r_packages.md)
- [🟩 Step 8 · Export](../🔴08-export/README.md)
  - [PyArrow for Parquet](docs/step8_pyarrow.md)
- [🟩 Step 9 · Harmonization](../🔴09-harmonization/README.md)
  - [Check the neuroCombat version](docs/step9_neurocombat.md)

## 🟩 Next

[Step 1](../🔴01-selection/README.md)

# 🟥 References

[Guides](#installation) · [Code](code/)
