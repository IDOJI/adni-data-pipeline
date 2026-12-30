# 🟥 Step 5 · Denoise fMRI and compute connectivity with XCP-D

## 🟩 Purpose

Use XCP-D to denoise eligible BOLD runs and compute regional measures and functional connectivity.

## 🟩 Input

Use the [Step 4B output folder](docs/04_00_postprocess.md#input) containing `preprocessed-pairs.json` and the complete `derivatives/fmriprep/` dataset. Load the [XCP-D image](../🔴00-installation/docs/step5_xcpd.md) before running Step 5.

<a id="run"></a>

## 🟩 Run 💝

[Run options](docs/04_00_postprocess.md#input-paths) · [XCP-D settings](docs/04_00_postprocess.md#pipeline-settings) · [Resource limits](docs/04_00_postprocess.md#resources) · [Work cleanup](docs/04_00_postprocess.md#cleanup-work)

<a id="cleanup-work"></a>

Set `REPO` and `ADNI_WORK_DIR`. Uncomment only the options you need, including the path options if you change the folder names. Leave the CPU and memory options commented to share available resources across XCP-D jobs. **Cleanup permanently deletes new XCP-D work files after each verified session.**

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step05_postprocessing-XCP-D"
PREVIOUS_STEP="Step04B_preprocessing-fMRIPrep"

(
  set --

  # Input and output folders
  # set -- "$@" --preprocessing-dir "$ADNI_WORK_DIR/$PREVIOUS_STEP"
  # set -- "$@" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"

  # XCP-D pipeline settings
  # set -- "$@" --license "$ADNI_WORK_DIR/license.txt"
  # set -- "$@" --templateflow "$ADNI_WORK_DIR/templateflow"

  # Computing resources (automatic by default)
  # set -- "$@" --max-cpus 8
  # set -- "$@" --max-memory-gib 32
  # set -- "$@" --max-jobs 2

  # Run controls
  # set -- "$@" --dry-run
  # set -- "$@" --cleanup-xcpd-work

  # set -- "$@" --help

  "$REPO/RS-fMRI+T1/.venv/bin/python" \
    "$REPO/RS-fMRI+T1/🔴05-postprocessing-XCP-D/code/04_00_postprocess.py" \
    "$ADNI_WORK_DIR" "$@"
)
```

<a id="output"></a>

## 🟩 Output

Follow `Step05_postprocessing-XCP-D/processed-pairs.json` to each [run report](docs/04_01_denoise_and_check_results.md#verify). Check successful runs in `Step05_postprocessing-XCP-D/derivatives/xcp_d/`. If all runs are skipped, no derivatives are published.

## 🟩 Next

[Step 6](../🔴06-archive-merge/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
