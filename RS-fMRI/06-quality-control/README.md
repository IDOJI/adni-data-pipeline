# 🟥 06 · Review scan quality and clinical eligibility

<a id="input"></a>

## 🟩 Input

Use completed imaging runs, MRIQC measures and the cohort’s `visual_review.tsv`. For Image ID sessions, both cohort QC commands check the EPI and T1 IDs and their acquisition dates against `metadata/bids_session_mapping.tsv`. Clinical eligibility also needs `DXSUM.csv` and `PTDEMOG.csv` in `LONI_download/clindata/` and the reviewed `review/confirmed-st-absence.csv`.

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

<a id="compute-cohort-mriqc-flags"></a>

### 🟨 Compute cohort MRIQC flags

Install R and the [cohort QC packages](../support/docs/00_03_installation.md#stage-software).

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/06-quality-control/code/06_00_review_cohort.py" "$BIDS" iqms
```

<a id="finalize-imaging-decisions"></a>

### 🟨 Finalize imaging decisions

Review the flags and complete `visual_review.tsv` before confirming cohort review.

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/06-quality-control/code/06_00_review_cohort.py" "$BIDS" finalize --cohort-complete
```

<a id="assess-clinical-eligibility"></a>

### 🟨 Assess clinical eligibility

```sh
"$RSFMRI/.venv/bin/python" "$RSFMRI/06-quality-control/code/06_00_review_cohort.py" "$BIDS" clinical
```

<a id="results"></a>

## 🟩 Results

Find cohort flags in `03-imaging/cohort-iqms/` and open `03-imaging/finalization.json` for the finalized imaging QC table. The clinical step records retained, held and excluded scans in `03-imaging/inclusion/inclusion_audit.tsv`.

## 🟩 Code and guides

[Code](code/) · [Stage guide](docs/06_00_review_cohort.md) · [All guides](docs/)

Scripts 06.03, 06.05 and 06.10 are unchanged and 06.02, 06.04 and 06.08–06.09 are adapted from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
