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

The `doctor` command prepares these folders for a new study. Before Step 1, add the IDA `EPI.csv` and `T1.csv` lists and the ADNI quality tables to `Step01_selection/1.clinical-data/`.

| Stage | Folder | Purpose |
| --- | --- | --- |
| **0** | `Step00_installation/` | Installation report. |
| **1** | `Step01_selection/1.clinical-data/` | IDA scan lists and quality tables. |
| **1** | `Step01_selection/2.selected-data/` | Selection output. |
| **1–2** | `Step01_selection/3.downloaded-dcm/` | Selected DICOM downloads. |

<a id="existing-study"></a>

### 🟨 Resume an existing study

Keep existing input and output folders in place. Earlier studies may use `collections/`, `LONI_download/`, `metadata/` and `review/`. Specify the existing folder paths when needed. Check the displayed paths if the command reports conflicting layouts.

## 🟩 Next

Return to the [stage installation guides](../README.md#stage-guides). Start with the Step 1 Python check and install the tools for the stages you plan to run.
