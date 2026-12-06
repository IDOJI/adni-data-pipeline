# 🟥 Review historical Clinica conversions

Use this guide when you have an existing Clinica BIDS export and its conversion tables. For new DICOMs, use the [stage 02 commands](../README.md#run).

<a id="install-review-dependencies"></a>

## 🟩 Install review dependencies

After [standard setup](../../support/docs/00_03_installation.md#install-the-python-environment), run from `RS-fMRI/`.

```sh
.venv/bin/python -m pip install -r 02-bids/code/post_clinica_qc/requirements.txt
```

## 🟩 Review the existing export

| Task | Code | Guide |
|---|---|---|
| Build the metadata table | [Mastersheet](../code/post_clinica_qc/create_mastersheet/02_05_build_mastersheet.py) | [Inputs and QC commands](02_06_review_clinica_conversion.md) |
| Check converted sessions | [Session QC](../code/post_clinica_qc/create_report/02_14_run_session_heuristics.py) | [Session checks and output TSVs](02_06_review_clinica_conversion.md#run) |
| Check the retained sessions against source QC | [Handoff validation](../code/02_19_validate_handoff.py) | [MRIQC input lists](02_07_validate_session_lists.md) |
