# Resource limits and code relationships

<a id="resource-limits"></a>

## Preview the allocation

Start Docker so the scheduler can read its capacity. Append `--dry-run` to the [Step 4B command](../README.md#run) to check the selected inputs and preview scheduling without starting imaging. For example, this limits automatic scheduling to two pairs.

```sh
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py" "$ADNI_WORK_DIR" \
  --dry-run --max-jobs 2
```

Review `cpu_limits`, `cpus_per_job`, `memory_gib_per_job` and `concurrent_jobs`. Compare `available_jobs` and `limiting_factors` to see what can start now. A preview does not verify the installed image digests or run the containers.

- **Automatic scheduling.** New studies divide CPU slots evenly among workers. The first acquisition calibrates memory and disk demand. `--max-jobs N` caps concurrency.
- **Fixed concurrency.** `--jobs N` requests N pairs from the first batch. A new study divides its CPU and memory budget among them. Choose only one of `--jobs` and `--max-jobs`.
- **Resource ceilings.** `--max-cpus` and `--max-memory-gib` limit total resources. System, Docker and Slurm limits, reservations and free disk space also constrain scheduling. Resumed studies retain the saved per-pair allocation.

Fixed-seed jobs use `--nprocs` for parallel tasks and one OpenMP thread per process. Check `validated_acquisitions_per_hour` in `Step04B_preprocessing-fMRIPrep/resources/*-schedule.jsonl` after processing.

<a id="script-origins"></a>

## Read the diagrams

Green nodes identify scripts from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3), including [project adaptations](../../../support/NOTICE.md). Yellow nodes identify project code. Gray nodes show data and external tools. Solid arrows show code dependencies and dotted arrows carry data or settings. See [script inputs and outputs](../code/README.md).

## Session workers

[Sessionwise preprocessing](../code/sessionwise_preprocessing/) is the default. The [Step 4B runner](../code/README.md#script-03-01) schedules verified pairs, checks each worker’s outputs and publishes the cohort handoff.

[Pair preparation](../code/bids_identity/) copies the selected BOLD and T1w pairs into isolated runtimes. The [session QC tools](../code/session_qc/) check acquisition settings at intake. These tools include code from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).

[![Step 4B checks and isolates each pair, runs MRIQC and fMRIPrep, then publishes verified outputs.](../../../../.github/diagrams/03_00_code_session.png)](../../../../.github/diagrams/03_00_code_session.png)

[Mermaid source](../../../../.github/diagrams/03_00_code_session.mmd) · [Shared imaging utilities](../../../support/start/_imaging.py) · [Pair preparation](../code/README.md#script-02-21)

## Slurm jobs

Submit the [Slurm job arrays](../code/slurm/) separately and split retry candidates by SyN eligibility. [Step 7](../../../🔴07-quality-control/README.md#run) flags cohort MRIQC outliers.

[![MRIQC group reports consume participant results. fMRIPrep jobs use BIDS filters, and their failure reports guide retries.](../../../../.github/diagrams/03_00_code_slurm.png)](../../../../.github/diagrams/03_00_code_slurm.png)

[Mermaid source](../../../../.github/diagrams/03_00_code_slurm.mmd)

## Session diagnostics

The [diagnostic tools](../code/diagnostics/) operate on session jobs and their execution records.

[![Session tools log registration, recover interrupted jobs and summarize timing.](../../../../.github/diagrams/03_00_code_tools.png)](../../../../.github/diagrams/03_00_code_tools.png)

[Mermaid source](../../../../.github/diagrams/03_00_code_tools.mmd)

## Volume workflow

The [volume-only workflow](../code/volume_workflow/) has its own seeded runner and output checks.

[![The seeded volume runner produces derivatives for QC mosaics, header repair and output audits.](../../../../.github/diagrams/03_00_code_volume.png)](../../../../.github/diagrams/03_00_code_volume.png)

[Mermaid source](../../../../.github/diagrams/03_00_code_volume.mmd)
