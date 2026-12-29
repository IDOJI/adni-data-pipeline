# 🟥 Step 5 · Denoise fMRI and compute connectivity with XCP-D

## 🟩 Purpose

Use XCP-D to denoise eligible BOLD runs and compute regional measures and functional connectivity.

## 🟩 Input

`03-imaging/preprocessed-pairs.json`, the [complete `derivatives/fmriprep/` dataset](docs/04_00_postprocess.md#input) and the [XCP-D image](../🔴00-installation/docs/00_01_software.md#docker-images).

<a id="run"></a>

## 🟩 Run

Choose one command before starting.

### 🟨 Keep temporary files (default)

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴05-postprocessing-XCP-D/code/04_00_postprocess.py" "$ADNI_WORK_DIR"
```

<a id="cleanup-work"></a>

### 🟨 Free disk space after each session

**[`--cleanup-xcpd-work`](docs/04_00_postprocess.md#cleanup-work) permanently deletes new XCP-D work directories after the session’s outputs pass verification.** Step 5 keeps existing work, derivatives, QC reports and execution records. Repeat the option when resuming to clean up new attempts.

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴05-postprocessing-XCP-D/code/04_00_postprocess.py" "$ADNI_WORK_DIR" --cleanup-xcpd-work
```

<a id="output"></a>

## 🟩 Output

Follow `03-imaging/processed-pairs.json` to each [run report](docs/04_01_denoise_and_check_results.md#verify). Check successful runs in `derivatives/xcp_d/`. If all runs are skipped, no derivatives are published.

## 🟩 Next

[Step 6](../🔴06-archive-merge/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
