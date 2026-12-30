# 🟥 Step 5 · Denoise fMRI and compute connectivity with XCP-D

## 🟩 Purpose

Use XCP-D to denoise eligible BOLD runs and compute regional measures and functional connectivity.

## 🟩 Input

`Step04B_preprocessing-fMRIPrep/preprocessed-pairs.json`, the [complete `Step04B_preprocessing-fMRIPrep/derivatives/fmriprep/` dataset](docs/04_00_postprocess.md#input) and the [XCP-D image](../🔴00-installation/docs/step5_xcpd.md).

<a id="run"></a>

## 🟩 Run 💝

- `REPO` — The full path to the `adni-data-pipeline/` repository from Step 0.
- `ADNI_WORK_DIR` — The full path to the study folder containing the Step 4B results.
- `STEP_NAME` — The folder name for XCP-D results, including denoised runs and connectivity matrices. Use `Step05_postprocessing-XCP-D` by default and keep the same name for retries.

### 🟨 Keep temporary files (default)

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step05_postprocessing-XCP-D"

"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴05-postprocessing-XCP-D/code/04_00_postprocess.py" \
  "$ADNI_WORK_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"
```

<a id="cleanup-work"></a>

### 🟨 Free disk space after each session

**[`--cleanup-xcpd-work`](docs/04_00_postprocess.md#cleanup-work) permanently deletes new XCP-D work directories after the session’s outputs pass verification.** Step 5 keeps existing work, derivatives, QC reports and execution records. Repeat the option when resuming to clean up new attempts.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step05_postprocessing-XCP-D"

"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴05-postprocessing-XCP-D/code/04_00_postprocess.py" \
  "$ADNI_WORK_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME" --cleanup-xcpd-work
```

<a id="output"></a>

## 🟩 Output

Follow `Step05_postprocessing-XCP-D/processed-pairs.json` to each [run report](docs/04_01_denoise_and_check_results.md#verify). Check successful runs in `Step05_postprocessing-XCP-D/derivatives/xcp_d/`. If all runs are skipped, no derivatives are published.

## 🟩 Next

[Step 6](../🔴06-archive-merge/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
