# 🟥 Step 9 · neuroCombat

## 🟩 Install the pinned Python packages

The [Step 0 command](../README.md#run) installs [the harmonization requirements](../../🔴09-harmonization/code/fc_harmonization/requirements.txt) alongside the shared packages. [Step 9](../../🔴09-harmonization/README.md) uses neuroCombat 0.2.12 for scanner adjustment. Keep the NumPy, pandas and SciPy versions in the same requirements file.

To repair an existing environment, run this from `RS-fMRI+T1/`.

```sh
.venv/bin/python -m pip install -r requirements.txt -r 🔴09-harmonization/code/fc_harmonization/requirements.txt
```

## 🟩 Check the version

```sh
.venv/bin/python -c 'from importlib.metadata import version; from neuroCombat import neuroCombat; print(version("neuroCombat"))'
```

Check for `0.2.12` before running the scanner audit and fitting ComBat.
