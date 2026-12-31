# XCP-D inputs and processing

[Run Step 5](../README.md#run) · [Check results](04_01_denoise_and_check_results.md#verify)

<a id="input-paths"></a>

## Run options

In the [Run block](../README.md#run), remove `#` from the desired lines, edit values and run the whole block.

| Option | Use |
|---|---|
| `--preprocessing-dir` | Set `PREVIOUS_STEP` to the recorded Step 4B folder. Default · automatic discovery. |
| `--step-dir` | Set `STEP_NAME` for a custom folder directly inside the study. Default · `Step05_postprocessing-XCP-D`. |
| `--license` | Override the Step 4B FreeSurfer license path. |
| `--templateflow` | Choose a writable cache. Default · `$ADNI_WORK_DIR/templateflow/`. |
| `--max-cpus 8` | Cap total CPU use at 8 cores. |
| `--max-memory-gib 32` | Cap total memory at 32 GiB. |
| `--max-jobs 2` | Limit the entire study to two concurrent XCP-D runs. |
| `--dry-run` | Preview inputs, slots and bottlenecks without starting jobs. |
| `--cleanup-xcpd-work` | Permanently delete [new work files](#cleanup-work) after verification. |
| `--help` | Print usage and exit. |

## Preview up to two jobs

Enable both lines. Review the plan, then comment out only `--dry-run` and rerun the block.

```sh
set -- "$@" --max-jobs 2
set -- "$@" --dry-run
```

<a id="input"></a>

## Study folder

Step 5 checks Step 4B outputs, receipts and BIDS copies against recorded hashes. It accepts `<PTID>_preprocessing.json` or the original `subject.json` from an older run. Keep the existing file in place. Each job mounts one fMRIPrep session read-only at `/input` and selects one resting BOLD run.

```text
$ADNI_WORK_DIR/
├── Step04B_preprocessing-fMRIPrep/
│   └── <PTID>/
│       ├── <PTID>_preprocessing.json
│       └── sessions/<pair>/
│           ├── pair_metadata.json
│           ├── mriqc/
│           └── fmriprep/
└── Step05_postprocessing-XCP-D/
    └── <PTID>/
        ├── <PTID>_postprocessing.json
        ├── .execution/Step05/work/xcp_d/
        └── sessions/<pair>/
            ├── pre_qc.json
            ├── archive_ready.json
            └── runs/<run-key>/xcp_d/          # Successful runs only
```

Keep Step 4B and `.execution/Step05/` for retries and [archiving](../../README.md#archive-commands) after all jobs stop.

<a id="processing-order"></a>

## Processing order

[![Runs that pass motion and duration checks proceed to denoising, censoring, regional measures and connectivity.](../../../.github/diagrams/04_00_postprocessing.png)](../../../.github/diagrams/04_00_postprocessing.png)

[Mermaid source](../../../.github/diagrams/04_00_postprocessing.mmd)

Step 5 checks each participant’s inputs and pre-QC decisions. The first eligible run starts alone. A duration skip advances the pilot to the next eligible run. A failed pilot stops the queue. After a successful pilot, Step 5 schedules runs across participants, giving each participant a turn before taking another run. Each participant’s first successful run must pass validation before their other runs can overlap.

XCP-D censors FD above 0.3 mm and requires 240 retained seconds. [XCP-D 26.2.0 methods](https://xcp-d.readthedocs.io/en/26.2.0/workflows.html)

<a id="pipeline-settings"></a>

## XCP-D pipeline settings

Step 5 inherits the preprocessing seed. Set paths before the first run. Retries reuse `<PTID>/.execution/Step05/xcpd.json` and the saved allocation.

<a id="resources"></a>

## Resources

[License and cache paths](#input-paths)

The scheduler plans concurrency from the total number of pending pairs, then schedules eligible BOLD runs. It accounts for other workloads, reserves 25% of memory and checks CPU, RAM and disk before each job. Host, Docker, cgroup and scheduler limits apply.

With 32 cores, 96 GiB and two participants with one pair each, the plan allows two jobs with 16 cores and 36 GiB each. Each process uses one thread. In a preview, `concurrent_jobs` is the planned limit and `available_jobs` shows the slots currently available.

Each participant keeps its own configuration, pilot receipt and QC reports. The first participant in a queue stores the shared schedule in `.execution/Step05/resources/postprocess-schedule.jsonl`.

<a id="restart"></a>

## Restart or resume

- **Resume** · Rerun with the same study and output. Step 5 verifies completed participants and groups unfinished ones by saved allocation. Each group and any new participants run in separate queues. Older studies retain flat outputs and `metadata/`. Omit `--step-dir` for shared `03-imaging/`.
- **Reset** · Back up the participant folder before deleting it. Removing the stage folder resets everyone. Rerun with Step 4B available. Failure history does not block retries. Rebuild downstream outputs after input or setting changes.

<a id="cleanup-work"></a>

## Remove temporary XCP-D files

[Step 5](../README.md#cleanup-work) keeps work by default. **Deletion is permanent.** Repeat `--cleanup-xcpd-work` on retries.

After each session’s last run, Step 5 checks QC, receipts, hashes and the recorded `/job/work` mount. Redirected paths or linked outputs block cleanup. Older archives use `attempt-<number>/work/`.

Only new successful attempts qualify. Dry runs, resumed, earlier, failed, partial and skipped attempts retain work. Step 5 keeps fMRIPrep, TemplateFlow and shared caches.

<a id="scripts"></a>

[Script roles, inputs and outputs](../code/README.md)

## Code relationships

Yellow · scripts. Gray · data and tools. Solid arrows · dependencies. Dotted arrows · data or settings.

### XCP-D

The study command checks the Step 4B receipt and published files before scheduling XCP-D. The motion and Euler calculations adapt the [statMIND protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).

[![The Step 5 coordinator verifies the preprocessing receipt and starts the seeded XCP-D runner. The backend launches the container and writes QC reports.](../../../.github/diagrams/04_00_code_xcpd.png)](../../../.github/diagrams/04_00_code_xcpd.png)

[Mermaid source](../../../.github/diagrams/04_00_code_xcpd.mmd) · [Postprocessing coordinator](../code/internal/xcpd_integrated_qc/_04_17_postprocessing.py) · [Receipt verification](../../support/pipeline/_preprocessed_pairs.py)

### Optional atlas analysis

[![Atlas extraction uses the catalog, optional frame and run mappings, and shared spatial checks. The coverage diagnostic reads the extraction results.](../../../.github/diagrams/04_00_code_atlas.png)](../../../.github/diagrams/04_00_code_atlas.png)

[Mermaid source](../../../.github/diagrams/04_00_code_atlas.mmd) · [Atlas code](../code/atlas_bold/)
