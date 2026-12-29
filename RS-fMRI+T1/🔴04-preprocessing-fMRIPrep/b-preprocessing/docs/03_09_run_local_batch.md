# Managed local batches

Use this [Mac controller](../../../support/docs/00_02_platform_execution.md) for a verified handoff with **one BOLD–T1w pair per participant per runtime**. It runs MRIQC, fMRIPrep and XCP-D. Review clinical and research eligibility separately.

For new [Step 1 selections](../../../🔴01-selection/docs/01_03_pair_epi_t1w.md), [verify all proposed pairs](../../a-preparation/docs/02_08_verify_image_pairs.md) and use [Step 4B](../README.md#run). This controller cannot read a selection CSV directly. Keep each repeated acquisition in a separate guarded runtime if using the controller. Never collapse rows by `VISCODE` or overwrite an earlier pair.

## Prepare the configuration

The handoff needs `_handoff/batch_manifest.json`, `_handoff/participants.tsv`, four hashed EPI/T1w NIfTI and JSON files per pair, and source-review evidence. Start Docker with the required images loaded. From `RS-fMRI+T1/` after [setup](../../../🔴00-installation/README.md), choose new private folders outside Git and cloud storage.

```sh
CONFIG="/absolute/path/to/new-private-config"
ROOT="/absolute/path/to/new-runtime"
mkdir -m 700 "$CONFIG" &&
cp 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/local_batch.seeded.example.json "$CONFIG/batch.json" &&
cp 🔴05-postprocessing-XCP-D/code/xcpd_linc.seeded.example.json "$CONFIG/xcpd.json"
```

In `batch.json`, set `root` to the absolute value of `$ROOT` and `xcpd_template` to the full path of the copied `xcpd.json`. Set handoff and binding paths, the source-review policy and its SHA-256 hash, shared compute settings, images and FreeSurfer license. Keep seed `1123` and `omp_nthreads=1` in both stages.

- **Templates.** MRIQC and fMRIPrep use their image defaults. The controller creates `$ROOT/templateflow/` for XCP-D.
- **Resources.** With `auto_resources`, preparation budgets all Docker CPUs and three quarters of its memory. The controller targets four CPUs and 16 GiB per slot, divides CPUs evenly and limits each container to 32 GiB. Handoff size and resources can reduce concurrency below five. Keep `max_subjects` at five. Use `max_cpus` and `max_memory_gib` for lower total budgets.
- **QC policy.** The XCP-D template requires `qc_policy_version=sessionwise-euler-nss-v1`, automatic non-steady-state removal and explicit Euler reference settings. The minimum of 10 independent reference participants is a project safeguard. A missing or old policy version blocks a new XCP-D runtime.

## Check and start the batch

Preparation verifies inputs and freezes the configuration and allocation in `$ROOT/config/batch.json`. Check registration counts and holds before starting imaging.

```sh
python support/workflow/00_04_local_batch_seeded.py --config "$CONFIG/batch.json" prepare &&
python support/workflow/00_04_local_batch_seeded.py --config "$ROOT/config/batch.json" status
```

Run one controller per runtime. Keep the original source version and configuration for an existing batch.

```sh
python support/workflow/00_04_local_batch_seeded.py --config "$ROOT/config/batch.json" watch
```

## Monitor the batch

Open `$ROOT/status.html` for progress and holds. The controller checks available disk space before admitting work.

| Under `$ROOT` | Contents |
|---|---|
| `cases/<subject>/` | BIDS, derivatives, work and attempt logs |
| `results/<PTID>/<pair>/` | Published preprocessing, XCP-D and QC reports |
| `control/jobs/`, `control/events.jsonl` | Case status, failures and holds |
