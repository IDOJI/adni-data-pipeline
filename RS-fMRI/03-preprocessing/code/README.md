# 03 · Code

Start with [03_00_preprocess.py](03_00_preprocess.py). For each eligible pair, the [seeded session runner](sessionwise_preprocessing/03_03_run_seeded_session.py) uses the [command builder](sessionwise_preprocessing/03_04_run_session.py) to launch MRIQC and [NiPreps fMRIPrep 25.2.7](https://github.com/nipreps/fmriprep/tree/25.2.7).

[statmind/](statmind/) contains the Slurm, QC and retry tools from the [original ADNI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).

| Source | Script numbers |
|---|---|
| Identical to the original | 03.12, 03.14, 03.15 |
| Adapted here | 03.07, 03.08, 03.09, 03.10, 03.11, 03.13 |

[Each script’s role and source](../docs/03_12_script_reference.md#script-origins)
