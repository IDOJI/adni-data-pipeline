# 🟥 Step 5 · Denoise fMRI and compute connectivity with XCP-D

## 🟩 Purpose

Denoise eligible resting-state BOLD runs with XCP-D and compute regional measures and functional connectivity (FC).

<a id="input"></a>

## 🟩 Required inputs

Use the same study’s `03-imaging/preprocessed-pairs.json` and complete `derivatives/fmriprep/` dataset from [Step 4](../04-preprocessing/README.md). [Load the XCP-D image](../support/docs/00_03_installation.md#load-xcp-d-when-starting-stage-04) and check the [derivative folder tree](docs/04_00_postprocess.md#input).

<a id="run"></a>

## 🟩 Run

[Set up Python](../support/docs/00_03_installation.md#install-the-python-environment) once. Use the same [study folder](../support/docs/00_04_setup.md) throughout. These defaults preserve paths already set in this terminal.

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
```

<a id="run-postprocessing"></a>

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/05-postprocessing/code/04_00_postprocess.py" "$ADNI_WORK_DIR"
```

Append `--dry-run` to preview the available resources and job slots.

<a id="results"></a>

## 🟩 Expected outputs

New XCP-D studies use the available CPU budget shared across concurrent pairs. Add `--dry-run` to inspect the allocation or `--max-cpus N` for an explicit ceiling. Existing runs keep their recorded resources.

`03-imaging/processed-pairs.json` records the processed cohort. Successful runs contribute denoised BOLD, ROI time series, Pearson FC, ALFF, ReHo and reports to `derivatives/xcp_d/`. [Output details](docs/04_01_denoise_and_check_results.md)

## 🟩 Verify

Check per-run status and reports. A pair can finish with runs skipped for insufficient retained time or failed preliminary QC. If all runs are skipped, no derivative dataset is published. See the [error workbook](../support/docs/00_04_setup.md#error-workbook) and case records.

## 🟩 Next step

[Export tables in Step 6](../06-export/README.md) or go directly to [Step 7 · Review the cohort](../07-quality-control/README.md).

<a id="code-and-guides"></a>

# 🟥 References

[Code](code/) · [Stage guide](docs/04_00_postprocess.md) · [All guides](docs/) · <a id="processing-order"></a>[Processing diagram](docs/04_00_postprocess.md#processing-order)
