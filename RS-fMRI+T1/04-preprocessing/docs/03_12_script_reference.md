# Step 4 · Scheduling and code relationships

Use `--jobs N` to request a fixed number of concurrent preprocessing pairs from the first batch. The scheduler divides the configured CPU and memory budget across those pairs in a new study. A resumed study retains its saved per-pair allocation. Check the plan with `--dry-run`. Disk space, reserved resources, and any `--max-cpus` or `--max-memory-gib` caps still apply. Use `--max-jobs` for an upper bound in automatic mode.

The scheduler records `validated_acquisitions_per_hour` in `$ADNI_WORK_DIR/03-imaging/resources/*-schedule.jsonl`.

<a id="script-origins"></a>

[Script roles, inputs and outputs](../code/README.md)

## 🟩 Code relationships

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project · Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

### 🟨 Default session workflow

[Sessionwise preprocessing](../code/sessionwise_preprocessing/) is the default. The coordinator dispatches one verified pair at a time to each worker.

[![03_00 starts the dispatcher. The shared coordinator schedules verified pairs, runs MRIQC and fMRIPrep through the seeded session runner, and calls the publisher.](../../../.github/diagrams/03_00_code_session.png)](../../../.github/diagrams/03_00_code_session.png)

[Mermaid source](../../../.github/diagrams/03_00_code_session.mmd) · [Shared coordinator](../../support/start/_imaging.py) · [Pair preparation](../../03-bids/code/README.md#script-02-21)

### 🟨 Optional Slurm jobs

Submit the [Slurm job arrays](../code/slurm/) separately and split retry candidates by SyN eligibility. Stage 06 also calls 03_09 for cohort MRIQC flags.

[![MRIQC group reports consume participant results. fMRIPrep jobs use BIDS filters, and their failure reports guide retries.](../../../.github/diagrams/03_00_code_slurm.png)](../../../.github/diagrams/03_00_code_slurm.png)

[Mermaid source](../../../.github/diagrams/03_00_code_slurm.mmd)

### 🟨 Optional session tools

The [diagnostic tools](../code/diagnostics/) operate on session jobs and their execution records.

[![Session tools log registration, recover interrupted jobs and summarize timing.](../../../.github/diagrams/03_00_code_tools.png)](../../../.github/diagrams/03_00_code_tools.png)

[Mermaid source](../../../.github/diagrams/03_00_code_tools.mmd)

### 🟨 Optional volume workflow

The [volume-only workflow](../code/volume_workflow/) has its own seeded runner and output checks.

[![The seeded volume runner produces derivatives for QC mosaics, header repair and output audits.](../../../.github/diagrams/03_00_code_volume.png)](../../../.github/diagrams/03_00_code_volume.png)

[Mermaid source](../../../.github/diagrams/03_00_code_volume.mmd)
