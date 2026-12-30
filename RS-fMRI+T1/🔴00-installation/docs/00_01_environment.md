# 🟥 Step 0 · Set up the environment

## 🟩 Purpose

Create the shared Python environment and private study folder for the pipeline.

## 🟩 Input

Install [Git](https://git-scm.com/install/) and [Python 3.11 or 3.12](https://www.python.org/downloads/) with `venv` and `pip`. On Windows, use a [WSL 2 terminal](../../support/docs/00_02_platform_execution.md#windows-with-wsl-2).

For Python 3.12, replace `python3.11` with `python3.12` in the command below.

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
python 🔴00-installation/code/00_00_check_layout.py
```

<a id="output"></a>

## 🟩 Output

The pipeline uses Python and its installed packages from `$REPO/RS-fMRI+T1/.venv/`. When the terminal prints `RS-fMRI+T1 study directories verified.`, it has checked the `code/`, `docs/` and `README.md` paths for Steps 0–9 in the repository.

In `$ADNI_WORK_DIR`, look for `Step00_installation/doctor-<commit>.json`. This report lists the stages and summarizes the source code checks. The filename includes the Git commit ID of the version checked. If you changed `STEP_NAME`, look in that folder instead of `Step00_installation/`.

The `doctor` command prepares these folders for a new study. **Before Step 1, add CSV files to `01-collections/` and `shared-clindata/`.** The step uses them to decide which images to download.

| Step | Folder in `$ADNI_WORK_DIR` | What goes there |
| --- | --- | --- |
| **0** | `Step00_installation/` | The pipeline saves the installation report. |
| **0–9** | `shared-metadata/` | The pipeline tracks step folders in `step-folders.json` and saves the scan pairs from Step 1 in `bids_session_mapping.tsv`. |
| **1** | `01-collections/` | Save the IDA scan lists as `EPI.csv` and `T1.csv`. |
| **1** | `shared-clindata/` | Save the ADNI quality tables, including `MRIQC.csv` and `NFQ.csv`. |
| **2** | `02-sourcedata/` | Extract the DICOM images selected in Step 1. |
| **7** | `shared-clindata/` | Add the clinical tables `DXSUM.csv` and `PTDEMOG.csv`. |
| **7** | `shared-review/` | Save your findings on missing slice timing in `confirmed-st-absence.csv`. |
| **9** | `shared-review/` | Save the reviewed scanner labels in `scanners.tsv`. |

<a id="existing-study"></a>

### 🟨 Resume an existing study

Use the same `ADNI_WORK_DIR` and keep each existing output folder name. For example, if your report is in `Step00/`, set `STEP_NAME="Step00"` when repeating setup. The commands recognize the earlier folder names automatically. Keep the files in their original locations and use those paths in any manual commands.

| New study | Earlier study |
| --- | --- |
| `01-collections/` | `collections/` |
| `02-sourcedata/` | `LONI_download/sourcedata/` |
| `shared-clindata/` | `LONI_download/clindata/` |
| `shared-metadata/` | `metadata/` |
| `shared-review/` | `review/` |

If the command reports mixed layouts, check the two paths it prints and use one set of folders per study.

## 🟩 Next

Return to the [stage installation guides](../README.md#stage-guides). Start with the Step 1 Python check and install the tools for the stages you plan to run.
