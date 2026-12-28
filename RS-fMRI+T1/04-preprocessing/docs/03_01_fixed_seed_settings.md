# Fixed-seed execution

New local runs use **master seed 1123**, **OMP1** and the `fixed-seed-v1` profile. fMRIPrep remains **25.2.7**; skull stripping is enabled.

To test other OMP/ITK limits, use [S13](../../05-postprocessing/docs/04_07_compare_thread_settings.md)
with new isolated runtimes. The experiment fixes BLAS at one, measures actual
preprocessing and XCP-D wall times, and compares derivatives against frozen
case-specific repeat-run envelopes. It does not relax this production profile or
establish scientific equivalence automatically.

## Seed controls by stage

| Stage | Control |
|---|---|
| MRIQC | Python/NumPy/ANTs seed 1123; deterministic enhancement and Atropos initialization |
| fMRIPrep | `--random-seed 1123 --skull-strip-fixed-seed --omp-nthreads 1` |
| XCP-D | `--random-seed 1123 --omp-nthreads 1` |
| R cohort fitting | `set.seed(1123)` and explicit isotree seed support |

Existing internal constants remain fixed: MRIQC QI2 `1191935`, FreeSurfer `1234`, R isotree `123456` and R example selection `1`. Every algorithm need not share the same number. Container numerical thread limits are also fixed to one.

## Run

Use the [local batch runner](03_09_run_local_batch.md) or the seeded stage entry points:

| Task | Entry point / configuration |
|---|---|
| Exact pair | `03-bids/code/bids_identity/_02_22_prepare_seeded_pair.py` |
| Sessionwise MRIQC/fMRIPrep | `04-preprocessing/code/sessionwise_preprocessing/_03_03_run_seeded_session.py` |
| Volume/aCompCor | `04-preprocessing/code/volume_workflow/03_20_seeded_volume_workflow.py` + its `config.seeded.example.json` |
| XCP-D | `05-postprocessing/code/xcpd_integrated_qc/_04_01_seeded_xcpd.py` + `05-postprocessing/code/xcpd_linc.seeded.example.json` |

For a standalone preprocessing YAML, include:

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

R fitting requires `rrobot` exposing `SHASH_out(..., iso_seed=...)`:

```sh
python support/workflow/_00_19_iqm_seeded.py \
  --config /ABS/iqm-cohort.yaml --out-dir /ABS/new-iqm-results --execute
```

**Records:** `<runtime>/seed_policy/` stores the policy and frozen implementation; stage logs/cache signatures store the effective command. A changed seed or implementation requires a new runtime.

The MRIQC adapter accepts only the audited image digest in `workflow/_seed_policy.py`; its package reports `24.1.0.dev0+gd5b13cb5.d20240826` despite the historical `24.0.2` tag. Historical/Slurm entry points do not automatically enable this profile. Fixed seeds do not guarantee identical floating-point results across machines; use the [comparison commands](../../support/reproducibility/00_07_run_examples.md#compare-two-runs).
