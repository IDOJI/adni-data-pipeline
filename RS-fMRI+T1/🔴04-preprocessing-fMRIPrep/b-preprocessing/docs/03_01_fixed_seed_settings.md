# Fixed seeds and thread limits

Local runs use `fixed-seed-v1`, seed `1123` and one OpenMP thread per process. Verify historical and Slurm runs separately.

## Check the effective settings

| Program | Seed controls |
|---|---|
| MRIQC | Python, NumPy and ANTs use 1123. The adapter controls enhancement and Atropos initialization. |
| fMRIPrep 25.2.7 | `--random-seed 1123 --skull-strip-fixed-seed --omp-nthreads 1` with skull stripping enabled |
| XCP-D 26.2.0 | `--random-seed 1123 --omp-nthreads 1` plus `seeds.master` in the [mounted TOML configuration](../../../support/workflow/_seed_policy.py) |
| [Cohort fitting in R](03_02_measure_image_quality.md#fit-cohort-iqm-thresholds) | `set.seed(1123)` plus explicit `iso_seed` support in `rrobot::SHASH_out` |

Internal seeds remain fixed at `1191935` for MRIQC QI2, `1234` for FreeSurfer, `123456` for R isotree and `1` for R example selection. The [MRIQC adapter](../../../support/workflow/fixed_seed_v1/seed_policy.py) accepts only the audited image digest. The `24.0.2` image tag contains package version `24.1.0.dev0+gd5b13cb5.d20240826`.

## Configure a standalone session

Use these fields in a [private preprocessing YAML](03_04_process_sessionwise.md#standalone-configuration). The [managed batch](03_09_run_local_batch.md) and [volume runner](03_06_run_volume_profile.md) have their own seeded templates.

```yaml
seed_policy: fixed-seed-v1
random_seed: 1123
work_revision: fixed-seed-v1
resources:
  cpus: 2
  omp_nthreads: 1
  workflow_memory_mb: 4000
  docker_memory: 16g
```

## Compare runs

Check `seed_policy/`, logs and cache signatures. Change seeds or implementations in a new runtime. Results can vary by machine.

The [thread experiment](../../../support/docs/00_21_compare_thread_settings.md) compares OpenMP and ITK limits with BLAS fixed at one thread. It measures runtime and derivative variation, with scientific equivalence assessed separately.
