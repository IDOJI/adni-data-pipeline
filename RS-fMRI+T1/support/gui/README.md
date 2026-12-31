# 🟥 Step 3 · Pipeline Manager

## 🟩 Install the optional interface

After [Step 0](../../🔴00-installation/docs/00_01_environment.md#run), install Streamlit and Rich from `RS-fMRI+T1/`.

```sh
if .venv/bin/python -m pip --version >/dev/null 2>&1; then
  .venv/bin/python -m pip install -r support/gui/requirements.txt
else
  uv pip install --python .venv/bin/python -r support/gui/requirements.txt
fi
```

## 🟩 Launch

On macOS, double-click [00_31_pipeline_manager.command](00_31_pipeline_manager.command) in Finder. From `RS-fMRI+T1/` on any supported system, run

```sh
bash support/gui/00_31_pipeline_manager.command
```

## 🟩 Build BIDS

1. Choose the study folder. **Previous step** defaults to `Step02_dicom-to-nifti` and **Output folder** to `Step03_BIDS`. The form recognizes earlier `Step02` and `Step03` folders. Select the exact input if several exist. Use a new or empty output folder. The batch ID defaults to the study folder name.
2. Select **Preview** to inspect the [Step 3 command](../../🔴03-bids/README.md#run), then **Run Step 3**. The original files stay intact.
3. **Complete** means the command finished successfully and verified the participant mappings. One T1w scan can appear in several sessions, so the number of BIDS images can exceed the original scan count.

**Save** stores the form in `~/.config/adni-pipeline/step3.json`. Use the restore button to reload it. The launcher listens on `127.0.0.1`. If `ADNI_WORK_DIR` is set in the launch environment, the form uses it for the study and reads `PREVIOUS_STEP` and `STEP_NAME` for the input and output folders.

## 🟩 Monitor a run

Reopen the same study to follow an active run or select an earlier one from **Run history**. Closing the browser leaves the worker running. Pausing the console freezes only the display. **Stop** cancels staging at the next safe point. Once publication starts, let it finish.

The console groups repeated progress updates. Search or filter events, inspect stdout and stderr, expand the view or download a ZIP with the full logs. Keep logs private. New `Step03_BIDS_❌fail/runs/<id>/` folders contain `run.json`, `events.jsonl`, `stdout.log` and `stderr.log`. Earlier `metadata/runs/` histories remain readable. The same run ID appears in [the error workbook](../docs/00_18_study_folder_by_stage.md#error-workbook) for recorded conversion errors.
