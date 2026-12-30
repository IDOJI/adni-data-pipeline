# 🟥 Step 9 · neuroCombat

## 🟩 Check the version

[Step 0](00_01_environment.md#run) installs the [harmonization packages](../../🔴09-harmonization/code/fc_harmonization/requirements.txt). From `RS-fMRI+T1/`, check that neuroCombat reports `0.2.12` before running [Step 9](../../🔴09-harmonization/README.md).

```sh
.venv/bin/python -c 'from importlib.metadata import version; from neuroCombat import neuroCombat; print(version("neuroCombat"))'
```
