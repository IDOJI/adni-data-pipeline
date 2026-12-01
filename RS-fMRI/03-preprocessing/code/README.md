# 🟥 03 · Code

Run [03_00_preprocess.py](03_00_preprocess.py) for sessionwise MRIQC and fMRIPrep on verified BOLD–T1w pairs.

<a id="session-runner"></a>

## 🟩 Code by task

| Folder | Role |
|---|---|
| [sessionwise_preprocessing/](sessionwise_preprocessing/) | Default workflow. The [dispatcher](sessionwise_preprocessing/03_01_imaging.py) uses the [seeded runner](sessionwise_preprocessing/03_03_run_seeded_session.py) and [command builder](sessionwise_preprocessing/03_04_run_session.py). Local batch settings live here. |
| [slurm/](slurm/) | Optional cluster execution. Submit MRIQC and fMRIPrep jobs and retry incomplete runs. |
| [diagnostics/](diagnostics/) | Flag cohort MRIQC outliers, inspect errors and registration logs, and summarize processing times. |
| [volume_workflow/](volume_workflow/) | Run the alternative volume-only profile and check its outputs. |

[Terminal command](../README.md#run-preprocessing) · [All 25 scripts in order](../docs/03_12_script_reference.md)
