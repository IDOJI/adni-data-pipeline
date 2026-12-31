# 🟥 Step 4B · Scripts

## 🟩 Default

| Script | Description |
|---|---|
| [03_00_preprocess.py](03_00_preprocess.py) | Run MRIQC and fMRIPrep for each participant using the Step 3 dataset or a matching Step 4A receipt. |

## 🟩 Optional sessionwise commands

| Script | Description |
|---|---|
| [02_22_prepare_seeded_pair.py](optional/sessionwise/02_22_prepare_seeded_pair.py) | Check the binding and prepare, inspect or run one isolated BOLD–T1w pair. |
| [03_03_run_seeded_session.py](optional/sessionwise/03_03_run_seeded_session.py) | Run one session from a standalone YAML configuration with fixed seeds. |
| [03_06_publish_pairs.py](optional/sessionwise/03_06_publish_pairs.py) | Verify both tool executions and publish a manually processed pair. |

## 🟩 Optional diagnostics

| Script | Description |
|---|---|
| [03_12_fmriprep_error_report.py](optional/diagnostics/03_12_fmriprep_error_report.py) | Classify failures from fMRIPrep logs and crash files and check BOLD availability. |
| [03_16_activate_when_idle.py](optional/diagnostics/03_16_activate_when_idle.py) | Enable registration logging on a managed runtime after active workers finish. |
| [03_17_log_registration.py](optional/diagnostics/03_17_log_registration.py) | Launch a manual fMRIPrep attempt and record ANTs registration iterations. |
| [03_19_export_processing_times.py](optional/diagnostics/03_19_export_processing_times.py) | Summarize elapsed time and retries from execution records. |

## 🟩 Configuration

| File | Description |
|---|---|
| [local_batch.seeded.example.json](config/local_batch.seeded.example.json) | Fixed-seed preprocessing defaults, pinned images and resource settings for local runs. |
| [local_batch.example.json](config/local_batch.example.json) | Local controller template for earlier runs. |

[Internal files](internal/README.md) · [Resource limits and source attribution](../docs/03_12_script_reference.md)

[Slurm scripts](../slurm/) · [Legacy volume workflow](../../../legacy/volume_workflow/)
