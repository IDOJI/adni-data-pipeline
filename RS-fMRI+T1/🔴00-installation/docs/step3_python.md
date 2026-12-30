# 🟥 Step 3 · Python for BIDS

## 🟩 Check the shared environment

The [Step 0 setup](00_01_environment.md#run) supplies the Python environment for [Step 3](../../🔴03-bids/README.md). The command copies NIfTI images and adds study fields to the JSON sidecars. Check that the command loads from `RS-fMRI+T1/`.

```sh
.venv/bin/python 🔴03-bids/code/02_00_prepare_bids.py --help
```

<a id="rich"></a>

## 🟩 Optional Rich terminal output

Install Rich for a progress display in an interactive terminal. The standard command also supports plain text.

```sh
.venv/bin/python -m pip install rich==14.3.4 &&
.venv/bin/python -c 'import rich'
```

For an environment created with uv, use `uv pip install --python .venv/bin/python rich==14.3.4`.
