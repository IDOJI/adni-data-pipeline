# Resource limits and code relationships

<a id="resource-limits"></a>

## Preview the allocation

Start Docker and use [`--dry-run`](03_11_run_options.md) to preview scheduling. Check image digests separately.

| Preview fields | Check |
|---|---|
| `cpu_limits`, `cpus_per_job`, `memory_gib_per_job` | Total CPU limit and per-worker allocation |
| `concurrent_jobs`, `available_jobs`, `limiting_factors` | Planned concurrency, available slots and bottlenecks |

With both `--max-jobs` and `--jobs` commented, Step 4B chooses how many pairs to run at once across participants. It considers the total pending pairs, available CPUs and RAM. It queues one pair per participant before adding their next pairs. Before starting each pair, it checks current resource use and free disk space.

`--max-jobs 2` limits automatic scheduling to two concurrent pairs. `--jobs 2` requests two concurrent pairs. Both limits apply to the entire run. Use only one of these options.

For a new run, leave `--max-cpus` and `--max-memory-gib` commented to use the full CPU allocation and share the available memory budget across jobs. The scheduler uses the lowest applicable host, Docker, cgroup and job scheduler limits. It accounts for other containers and active reservations.

Automatic scheduling reserves 25% of the memory limit for overhead. With 32 CPUs, 96 GiB of RAM available to Docker and ten participants with one pending pair each, the memory budget is 72 GiB. With both job options commented, Step 4B plans four concurrent pairs with 8 CPUs and 18 GiB each. With `--max-jobs 2`, it plans two pairs with 16 CPUs and 36 GiB each.

On a first run, the scheduler starts one pair to measure memory and disk demand. The preview can therefore show one available slot even when the plan allows more. After that pair finishes successfully, Step 4B can start more pairs up to the planned count.

Set either resource limit to lower its total budget. Before the first automatic job, the [scheduler](../../../support/workflow/_imaging_scheduler.py) checks available RAM every 20 seconds and waits until at least 8 GiB is available. If 12 GiB becomes available within the budget, it can start one pair with 12 GiB. The preview is a snapshot. Step 4B saves the allocation when it admits the first pair.

On resume, Step 4B preserves each started participant’s saved CPU and memory allocation. It runs separate queues for different saved allocations and for new participants. The preview shows a plan for each queue.

Fixed seeds use `--nprocs` and one OpenMP thread per process. Check `validated_acquisitions_per_hour` in the first queued participant’s `<PTID>/.execution/Step04B/resources/preprocess-schedule.jsonl`. The rate covers the whole queue.

<a id="script-origins"></a>

## Read the diagrams

The session intake tools and fMRIPrep failure classifier come from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3). See the [adaptation notes](../../../support/NOTICE.md) for project changes. The diagrams show these sources in green, project code in yellow and data or tools in gray. Solid arrows show dependencies. Dotted arrows show data or settings. [Script index](../code/README.md)

## Session workers

The [session workers](../code/internal/README.md) prepare isolated pairs for intake, then process eligible sessions and publish verified results.

[![Step 4B checks and isolates each pair, runs MRIQC and fMRIPrep, then publishes verified outputs.](../../../../.github/diagrams/03_00_code_session.png)](../../../../.github/diagrams/03_00_code_session.png)

[Mermaid source](../../../../.github/diagrams/03_00_code_session.mmd) · [Shared imaging utilities](../../../support/start/_imaging.py)

## Session diagnostics

[Registration traces](03_05_log_ants_iterations.md) · [Processing times](03_10_summarize_processing_times.md)

[![Session tools log registration, recover interrupted jobs and summarize timing.](../../../../.github/diagrams/03_00_code_tools.png)](../../../../.github/diagrams/03_00_code_tools.png)

[Mermaid source](../../../../.github/diagrams/03_00_code_tools.mmd)
