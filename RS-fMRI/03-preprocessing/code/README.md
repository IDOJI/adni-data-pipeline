# 03 · Code

Run [03_00_preprocess.py](03_00_preprocess.py) for MRIQC and fMRIPrep. The session runner launches the pinned [NiPreps fMRIPrep 25.2.7](https://github.com/nipreps/fmriprep/tree/25.2.7) container.

[statmind/](statmind/) contains scripts from the [original ADNI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).

| Source | Script numbers |
|---|---|
| Identical to the original | 03.12, 03.14, 03.15 |
| Adapted here | 03.07, 03.08, 03.09, 03.10, 03.11, 03.13 |

The numbered entry point and [session workflow](sessionwise_preprocessing/) run preprocessing. The [volume workflow](volume_workflow/) is a separate local profile.

[Each script’s role and source](../docs/03_12_script_reference.md#script-origins)
