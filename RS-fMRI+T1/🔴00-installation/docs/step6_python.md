# 🟥 Step 6 · Python for batch archives

## 🟩 Check the archive tools

[Step 0](00_01_environment.md#run) sets up Python and openpyxl for [Step 6](../../🔴06-archive-merge/README.md). For a single study, skip to [Step 7 setup](step7_r.md).

For multiple batches, run this from `RS-fMRI+T1/` and look for `pack`, `verify` and `merge`.

```sh
.venv/bin/python -c 'import zipfile, openpyxl' &&
.venv/bin/python 🔴06-archive-merge/code/06_00_archive.py --help
```
