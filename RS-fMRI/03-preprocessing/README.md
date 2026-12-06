# 🟥 03 · Preprocess fMRI with fMRIPrep

<a id="input"></a>

## 🟩 Input

Pass **`$ADNI_WORK_DIR/bids`** to the preprocessing command. After stage 02 `bind`, the key input paths look like this for one synthetic participant and one verified session.

```text
adni-work/                                      # $ADNI_WORK_DIR
├── bids/                                       # $BIDS: pass this folder to stage 03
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
├── 02-bids/binding/07.binding-receipt.json      # Stage 02 verification record
├── metadata/bids_session_mapping.tsv            # Image IDs and acquisition dates
├── license.txt                                  # FreeSurfer license
└── templateflow/                                # Populated TemplateFlow cache
```

Each verified EPI–T1 pair has its own `ses-…/` folder. Keep the stage 01 and 02 outputs in place so preprocessing can verify the files listed in the receipt. Before running, [load the MRIQC and fMRIPrep images](../support/docs/00_03_installation.md#load-the-stage-03-preprocessing-images).

<a id="input-paths"></a>[Raw BIDS and paired-session trees](docs/03_00_preprocess.md#input-paths) · [External BIDS](../support/docs/00_04_setup.md#external-bids)

<a id="run"></a>

## 🟩 Run

Set the first two paths to match your computer. In the examples, `$HOME` is your home folder.

- **`REPO`** — the folder where you keep the `adni-data-pipeline` code. If you already cloned the repository, use the folder that contains `RS-fMRI/`.
- **`ADNI_WORK_DIR`** — the private study folder you used in stages 01 and 02. Choose the folder that contains both `bids/` and `02-bids/`, shown as `adni-work/` in the [input tree](#input).

The next two paths are built from those values in the shell block below.

- **`BIDS`** — the verified scan dataset at `$ADNI_WORK_DIR/bids`. It contains `dataset_description.json` and the `sub-…/` participant folders. This is the input you pass to preprocessing.
- **`RSFMRI`** — the code folder at `$REPO/RS-fMRI`. It contains the project's Python interpreter (`.venv/bin/python`) and the stage 03 script (`03-preprocessing/code/03_00_preprocess.py`).

```sh
REPO="$HOME/adni-data-pipeline"
ADNI_WORK_DIR="$HOME/adni-work"
BIDS="$ADNI_WORK_DIR/bids"
RSFMRI="$REPO/RS-fMRI"
[ -e "$REPO/.git" ] || git clone https://github.com/IDOJI/adni-data-pipeline.git "$REPO"
```

<a id="run-preprocessing"></a>

On a new checkout, [install the Python environment](../support/docs/00_03_installation.md#install-the-python-environment) after cloning. Then run this command in the same terminal so it can use the paths you set above.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/03-preprocessing/code/03_00_preprocess.py" "$BIDS"
```

<a id="results"></a>

## 🟩 Results

Find the preprocessed images, confounds and participant reports in `derivatives/fmriprep/`. Each functional output keeps the verified Image ID session label. The case archive under `03-imaging/results/<PTID>/<pair>/` retains the MRIQC measures and the preprocessing evidence. Completed pairs are listed in `03-imaging/preprocessed-pairs.json`.

## 🟩 Code and guides

[Code](code/) · [Stage guide](docs/03_00_preprocess.md) · [All guides](docs/) · <a id="processing-order"></a>[Processing diagram](docs/03_00_preprocess.md#processing-order)

<a id="scripts-and-source"></a>[Script table and origins](docs/03_12_script_reference.md)

Scripts 03.12 and 03.14–03.15 are unchanged and 03.07–03.11 and 03.13 are adapted from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
