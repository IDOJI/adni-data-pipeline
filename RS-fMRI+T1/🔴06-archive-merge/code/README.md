# 🟥 Step 6 · Scripts

| Origin<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [06_00_archive.py](06_00_archive.py) | **Default** · entry point | [Pack, verify and merge study archives.](#script-06-00) |

<a id="script-06-00"></a>

## 🟩 [06_00_archive.py](06_00_archive.py)

Start here to back up individual participants, transfer a study or combine batches before Step 7.

Use `pack` to write a ZIP per PTID. Use `verify` with individual paths or a ZIP directory. The [clinical option](../docs/06_00_archive.md#clinical-records) includes only the corresponding participant’s rows. Use `merge` with `--step-dir` to register a cohort for Step 7 or `--output` to create a standalone cohort.
