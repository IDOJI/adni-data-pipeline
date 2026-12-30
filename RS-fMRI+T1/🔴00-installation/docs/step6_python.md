# 🟥 Step 6 · Python for batch archives

## 🟩 Check the archive tools

The [shared setup](../README.md#run) supplies Python's ZIP support and openpyxl for `processing_master.xlsx`. Check the archive command and the workbook library from `RS-fMRI+T1/`.

```sh
.venv/bin/python -c 'import zipfile, openpyxl' &&
.venv/bin/python 🔴06-archive-merge/code/06_00_archive.py --help
```

Look for `pack`, `verify` and `merge`. Use [Step 6](../../🔴06-archive-merge/README.md) for multiple batches or go directly to [Step 7](../../🔴07-quality-control/README.md) for one study.
