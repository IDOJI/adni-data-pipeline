# 🟥 Step 6 · Internal files

## 🟩 Packing and merging

Consult these modules to trace how a participant’s files move from the source study into a ZIP and then into a new workspace.

| Script | Description |
|---|---|
| [_06_01_pack.py](_06_01_pack.py) | Locate study files, group them by PTID and write an independent ZIP for each selected participant. |
| [_06_02_merge.py](_06_02_merge.py) | Verify archive contents, reconcile repeated visits and assemble a cohort or a fresh Step 4A dataset. |

## 🟩 Batch and participant checks

Review these checks when verification reports conflicting settings, scan identities or file hashes.

| Script | Description |
|---|---|
| [_06_03_batch.py](_06_03_batch.py) | Match source files to each participant and compare preprocessing settings across batches. |
| [_06_04_subjects.py](_06_04_subjects.py) | Compare participant mappings and sidecar hashes with the files recorded in each archive. |

[Script index](../README.md) · [Shared utilities](../../../support/00_05_scripts.md#shared-modules)
