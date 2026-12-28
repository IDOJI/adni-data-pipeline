# 🟥 Step 7 · Review scan quality and clinical eligibility

## 🟩 Purpose

Review imaging quality across the cohort, then check clinical eligibility for the included scans. You can repeat the preview until you are ready to finalize.

<a id="input"></a>

## 🟩 Required inputs

- For imaging, use [Step 5](../05-postprocessing/README.md) runs, MRIQC measures, the Step 1 session mapping and [R packages for cohort QC](../support/docs/00_03_installation.md#stage-software). The Step 6 export is optional.
- Keep the bound BOLD JSON and NIfTI files and the QC tables registered in Step 1 available for [phase-encoding review](docs/06_00_review_cohort.md#phase-encoding-review).
- For clinical eligibility, supply `DXSUM.csv` and `PTDEMOG.csv` in `LONI_download/clindata/` and [reviewed slice timing evidence](#clinical-input) in `review/confirmed-st-absence.csv`.

<a id="run"></a>

## 🟩 Run

[Set up Python](../support/docs/00_03_installation.md#install-the-python-environment) once. Use the same [study folder](../support/docs/00_04_setup.md) throughout. These defaults preserve paths already set in this terminal.

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
```

<a id="compute-cohort-mriqc-flags"></a>

### 🟨 Compute cohort MRIQC flags

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/07-quality-control/code/06_00_review_cohort.py" "$ADNI_WORK_DIR" iqms
```

### 🟨 Preview and resolve reviews

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/07-quality-control/code/06_00_review_cohort.py" "$ADNI_WORK_DIR" preview
```

Read `review-preview.tsv` in `03-imaging/postprocessing/<config-id>/`. For each requested review, inspect the linked reports and edit **`visual_review.tsv`** in that folder. Leave the identity columns intact.

- Record `visual_qc_status` (`pass`, `fail` or `pending`), `visual_qc_reason`, `reviewer` and `review_date`.
- If the Euler reference is insufficient, also complete `euler_visual_qc_status` and `euler_visual_qc_reason` after anatomical review. [Review criteria](../05-postprocessing/docs/04_01_denoise_and_check_results.md)
- If `phase_qc_status` is `mismatch`, review the original JSON and the Mayo direction mapped to the NIfTI axes. Record `phase_review_status` (`pass`, `fail` or `pending`), `phase_review_reason`, `reviewer` and `review_date`. An unresolved mismatch blocks inclusion. A missing Mayo direction is `not_comparable`. [Comparison rules](docs/06_00_review_cohort.md#phase-encoding-review)

Repeat `preview` and check the pending count. Previous review files are preserved in `manual_review_history/`. The preview leaves final decisions unpublished. If flags are stored elsewhere, pass the same `--mriqc-flags "/path/to/flags.tsv"` to both `preview` and `finalize`.

<a id="finalize-imaging-decisions"></a>

### 🟨 Finalize imaging decisions

Run once when cohort review is complete. Finalization checks the decisions again.

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/07-quality-control/code/06_00_review_cohort.py" "$ADNI_WORK_DIR" finalize --cohort-complete
```

Pending reviews block finalization by default. Only add `--allow-pending` when deliberately leaving those runs out of the clinical handoff. After finalization, this study cannot reopen the imaging review.

<a id="assess-clinical-eligibility"></a><a id="clinical-input"></a>

### 🟨 Assess clinical eligibility

Use this CSV header for the reviewed `review/confirmed-st-absence.csv`. Add one row per confirmed absence, with `ST_STATUS` set to `confirmed_absent` and a traceable `EVIDENCE_REF`. A header-only file is appropriate after review confirms zero such exclusions. A missing sidecar alone is insufficient evidence.

```csv
IMAGE_ID,PTID,MRI_STUDY_DATE,ST_STATUS,EVIDENCE_REF
```

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/07-quality-control/code/06_00_review_cohort.py" "$ADNI_WORK_DIR" clinical
```

<a id="results"></a>

## 🟩 Expected outputs

The cohort flags are in `03-imaging/cohort-iqms/`. Open `03-imaging/finalization.json` for the finalized imaging table. The clinical step writes `03-imaging/inclusion/inclusion_audit.tsv`.

## 🟩 Verify

Cross-check final imaging decisions and `INCLUSION_STATUS`. The file `retained_sessions.tsv` includes both `eligible` and `pending` rows. Keep pending, held and excluded records out of the analysis. The metadata audit leaves `ANALYSIS_READY=False`. [Eligibility policy](docs/06_05_audit_eligibility.md)

## 🟩 Next step

Document the final study cohort. For cross-sectional scanner harmonization, prepare the [scanner table](../08-harmonization/docs/07_01_fit_fc_harmonization.md#prepare-private-inputs) and continue to [Step 8](../08-harmonization/README.md).

<a id="code-and-guides"></a>

# 🟥 References

[Code](code/) · [Stage guide](docs/06_00_review_cohort.md) · [All guides](docs/)

Scripts 06.03, 06.05 and 06.10 are unchanged and 06.02, 06.04 and 06.08–06.09 are adapted from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
