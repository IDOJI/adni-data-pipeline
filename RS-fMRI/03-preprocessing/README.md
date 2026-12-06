# 🟥 03 · Preprocess fMRI with fMRIPrep

<a id="input"></a>

## 🟩 Input

Pass the **`$ADNI_WORK_DIR`** study folder to the preprocessing command. It finds the BIDS dataset under `bids/` and checks it against the stage 02 binding receipt. The layout below shows one synthetic participant and one verified session.

```text
adni-work/                                      # Pass this study folder to stage 03
├── bids/                                       # Raw BIDS dataset found by stage 03
│   ├── dataset_description.json
│   ├── participants.tsv
│   └── sub-999S9999/
│       └── ses-EPII901T1I902/
│           ├── func/                           # Resting-state EPI, Image ID I901
│           │   ├── sub-999S9999_ses-EPII901T1I902_task-rest_bold.nii.gz
│           │   └── sub-999S9999_ses-EPII901T1I902_task-rest_bold.json
│           └── anat/                           # T1-weighted MRI, Image ID I902
│               ├── sub-999S9999_ses-EPII901T1I902_T1w.nii.gz
│               └── sub-999S9999_ses-EPII901T1I902_T1w.json
├── metadata/bids_session_mapping.tsv            # Image IDs and acquisition dates
├── license.txt                                  # FreeSurfer license
└── templateflow/                                # Populated TemplateFlow cache
```

Each verified EPI–T1 pair has its own `ses-…/` folder. The stage 02 `bind` command writes the verification record at `02-bids/binding/07.binding-receipt.json` under the study folder. Stage 03 reads it automatically. Before running, load the required container images. [MRIQC and fMRIPrep setup](../support/docs/00_03_installation.md#load-the-stage-03-preprocessing-images)

<a id="input-paths"></a>[Raw BIDS and paired-session trees](docs/03_00_preprocess.md#input-paths) · [External BIDS](../support/docs/00_04_setup.md#external-bids)

<a id="run"></a>

## 🟩 Run

Set these two paths to match your local checkout and study. In the examples, `$HOME` is your home folder.

- **`REPO`** — the existing local `adni-data-pipeline` folder that contains `RS-fMRI/`.
- **`ADNI_WORK_DIR`** — the private study folder that contains the `bids/` image dataset. See the [input tree](#input).

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
```

<a id="run-preprocessing"></a>

If you still need the Python environment, follow the [Python setup instructions](../support/docs/00_03_installation.md#install-the-python-environment). Run the command in the same terminal. It finds Python and the preprocessing script under `$REPO/RS-fMRI` and reads the verified dataset at `$ADNI_WORK_DIR/bids`.

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/03-preprocessing/code/03_00_preprocess.py" \
  "$ADNI_WORK_DIR"
```

<a id="results"></a>

## 🟩 Results

Find the preprocessed images, confounds and participant reports in `derivatives/fmriprep/`. Each functional output keeps the verified Image ID session label. The case archive under `03-imaging/results/<PTID>/<pair>/` retains the MRIQC measures and the preprocessing evidence. Completed pairs are listed in `03-imaging/preprocessed-pairs.json`.

## 🟩 Code and guides

[Code](code/) · [Stage guide](docs/03_00_preprocess.md) · [All guides](docs/) · <a id="processing-order"></a>[Processing diagram](docs/03_00_preprocess.md#processing-order)

<a id="scripts-and-source"></a>[Script table and origins](docs/03_12_script_reference.md)

Scripts 03.12 and 03.14–03.15 are unchanged and 03.07–03.11 and 03.13 are adapted from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
