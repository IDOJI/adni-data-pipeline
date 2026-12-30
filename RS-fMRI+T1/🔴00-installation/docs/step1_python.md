# 🟥 Step 1 · Python for scan selection

## 🟩 Install and check Python

Run the [shared setup](../README.md#run) once. It creates `.venv/` and installs the [Python packages](../../requirements.txt) for the study. Step 1 reads the IDA collections and source QC tables with Python. Use this check from `RS-fMRI+T1/` to confirm the selection command loads.

```sh
.venv/bin/python 🔴01-selection/code/01_00_select_scans.py --help
```

When the help text appears, follow the [Step 1 input guide](../../🔴01-selection/README.md).
