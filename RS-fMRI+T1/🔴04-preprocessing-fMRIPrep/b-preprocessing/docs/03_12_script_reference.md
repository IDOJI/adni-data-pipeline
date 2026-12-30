# Resource limits and code relationships

<a id="resource-limits"></a>

## Preview the allocation

Start Docker and use [`--dry-run`](03_11_run_options.md) to preview scheduling. Check image digests separately.

| Preview fields | Check |
|---|---|
| `cpu_limits`, `cpus_per_job`, `memory_gib_per_job` | Total CPU limit and per-worker allocation |
| `concurrent_jobs`, `available_jobs`, `limiting_factors` | Planned concurrency, available slots and bottlenecks |

The scheduler splits CPUs evenly and uses the first acquisition to estimate memory and disk demand. `--max-jobs` caps concurrency. `--jobs` requests a fixed count from the first batch.

For a new run, leave `--max-cpus` and `--max-memory-gib` commented to use the full CPU allocation and share the available memory budget across jobs. The scheduler uses the lowest applicable host, Docker, cgroup and Slurm limits. It accounts for other containers and active reservations.

Automatic scheduling reserves 25% of the memory limit for overhead and checks available RAM before each job. For example, with 32 CPUs, 96 GiB of RAM available to Docker and two pending pairs, the budget is 72 GiB. Each job gets 16 CPUs and 36 GiB when both can run together. The first pair runs alone to measure demand.

Set either option to lower that resource's total budget. Retries reuse the saved per-job allocation.

Fixed seeds use `--nprocs` and one OpenMP thread per process. Check `validated_acquisitions_per_hour` in `Step04B_preprocessing-fMRIPrep/resources/*-schedule.jsonl`.

<a id="script-origins"></a>

## Read the diagrams

Green · [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) and [adaptations](../../../support/NOTICE.md). Yellow · project code. Gray · data and tools. Solid arrows show dependencies, dotted arrows show data or settings. [Script index](../code/README.md)

## Session workers

The [session runner](../code/README.md#script-03-01) schedules pairs and publishes verified results. [Pair preparation](../code/bids_identity/) isolates inputs for [session QC](../code/session_qc/).

[![Step 4B checks and isolates each pair, runs MRIQC and fMRIPrep, then publishes verified outputs.](../../../../.github/diagrams/03_00_code_session.png)](../../../../.github/diagrams/03_00_code_session.png)

[Mermaid source](../../../../.github/diagrams/03_00_code_session.mmd) · [Shared imaging utilities](../../../support/start/_imaging.py) · [Pair preparation](../code/README.md#script-02-21)

## Slurm jobs

Submit the [Slurm job arrays](../code/slurm/) separately and split retry candidates by SyN eligibility. [Step 7](../../../🔴07-quality-control/README.md#run) flags cohort MRIQC outliers.

[![MRIQC group reports consume participant results. fMRIPrep jobs use BIDS filters, and their failure reports guide retries.](../../../../.github/diagrams/03_00_code_slurm.png)](../../../../.github/diagrams/03_00_code_slurm.png)

[Mermaid source](../../../../.github/diagrams/03_00_code_slurm.mmd)

## Session diagnostics

[Diagnostic tools](../code/diagnostics/)

[![Session tools log registration, recover interrupted jobs and summarize timing.](../../../../.github/diagrams/03_00_code_tools.png)](../../../../.github/diagrams/03_00_code_tools.png)

[Mermaid source](../../../../.github/diagrams/03_00_code_tools.mmd)

## Volume workflow

[Volume-only runner and checks](../code/volume_workflow/)

[![The seeded volume runner produces derivatives for QC mosaics, header repair and output audits.](../../../../.github/diagrams/03_00_code_volume.png)](../../../../.github/diagrams/03_00_code_volume.png)

[Mermaid source](../../../../.github/diagrams/03_00_code_volume.mmd)
