# 🟥 Step 8 · PyArrow for Parquet

## 🟩 Install PyArrow

For `--format parquet`, install PyArrow 20.0.0 in the [shared Python environment](00_01_environment.md#run). This version works with the NumPy version pinned for Step 9. Run from `RS-fMRI+T1/`.

```sh
.venv/bin/python -m pip install pyarrow==20.0.0 &&
.venv/bin/python -c 'import pyarrow; print(pyarrow.__version__)'
```

For an environment created with uv, use `uv pip install --python .venv/bin/python pyarrow==20.0.0`.

## 🟩 Choose an export format

Check for `20.0.0` before using [Parquet export](../../🔴08-export/docs/05_01_load_analysis_outputs.md). TSV and BIDS use the shared Python environment. For RDS, reuse [Rscript from Step 7](step7_r.md).
