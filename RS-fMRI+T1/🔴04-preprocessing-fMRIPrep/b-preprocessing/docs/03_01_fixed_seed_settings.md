# Fixed seeds and thread limits

New local runs use `fixed-seed-v1`, master seed `1123` and one OpenMP thread per process. Parallel workflow tasks can still run together. Historical and Slurm runners require separate verification.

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

The runtime’s `seed_policy/` folder preserves the policy and implementation. Check stage logs and cache signatures for the actual command. Use a new runtime when changing the seed or implementation. Floating-point results may differ across machines even with [identical seeds](../../../support/reproducibility/00_07_run_examples.md#compare-two-runs).

The [thread comparison experiment](../../../🔴05-postprocessing-XCP-D/docs/04_07_compare_thread_settings.md) varies OpenMP and ITK limits in isolated runtimes while keeping BLAS at one thread. It measures preprocessing and XCP-D wall time and compares derivatives with frozen ranges from repeat runs of each case. Assess scientific equivalence separately.
