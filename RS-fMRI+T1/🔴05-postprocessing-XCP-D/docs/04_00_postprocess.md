# XCP-D inputs and processing

[Run Step 5](../README.md#run) · [Check results](04_01_denoise_and_check_results.md#verify)

<a id="input"></a><a id="input-paths"></a>

## Study folder

In the [Run block](../README.md#run), set `REPO` to the absolute path of the repository and `ADNI_WORK_DIR` to the study folder used for Step 4B. Remove the leading `#` from each option you need. The final `"$@"` passes the selected options to Python and preserves spaces in paths.

- **Step 4B input.** Step 5 finds the recorded preprocessing folder automatically. To specify it explicitly, set `PREVIOUS_STEP` to the folder name used for `STEP_NAME` in Step 4B and uncomment `--preprocessing-dir`. Step 5 checks that the path matches the study’s Step 4B folder before creating the output folder.
- **Step 5 output.** New runs use `Step05_postprocessing-XCP-D` by default. To choose another folder directly inside the study, edit `STEP_NAME` and uncomment `--step-dir`. Keep the same folder for retries.

Step 5 checks the Step 4B participant outputs, execution records and isolated BIDS copies against the hashes recorded at publication. It then mounts the required fMRIPrep session read-only at `/input`. Each job selects one recorded subject, session and resting BOLD run. New runs publish subject folders only under the named Step 5 output. Receipts, logs, locks, execution derivatives and review records are kept separately under `$ADNI_WORK_DIR/Step05_postprocessing-XCP-D/<PTID>/.execution/Step05/`. Older studies may use `metadata/` and keep their flat outputs in place. Resume them at their recorded paths. For a legacy study that shares `03-imaging/` across both steps, omit `--step-dir` to resume in that folder.

```text
$ADNI_WORK_DIR/
├── Step04B_preprocessing-fMRIPrep/
│   └── <PTID>/
│       ├── subject.json
│       └── sessions/<pair>/
│           ├── pair_metadata.json
│           ├── mriqc/
│           └── fmriprep/
└── Step05_postprocessing-XCP-D/
    └── <PTID>/
        ├── subject.json
        ├── .execution/Step05/work/xcp_d/
        └── sessions/<pair>/
            ├── pre_qc.json
            ├── archive_ready.json
            └── runs/<run-key>/xcp_d/          # Successful runs only
```

Each `subject.json` lists the session outcomes. Only successful runs publish XCP-D files under their run keys. Keep `Step05_postprocessing-XCP-D/<PTID>/.execution/Step05/` and the Step 4B state for retries and Step 6 packing.

<a id="processing-order"></a>

## Processing order

[![Runs that pass motion and duration checks proceed to denoising, censoring, regional measures and connectivity.](../../../.github/diagrams/04_00_postprocessing.png)](../../../.github/diagrams/04_00_postprocessing.png)

[Mermaid source](../../../.github/diagrams/04_00_postprocessing.mmd)

The first eligible run serves as a pilot. After validation, the scheduler can run other pairs concurrently. XCP-D censors frames with framewise displacement (FD) above 0.3 mm and requires at least 240 seconds of retained data. [XCP-D 26.2.0 methods](https://xcp-d.readthedocs.io/en/26.2.0/workflows.html)

<a id="pipeline-settings"></a>

## XCP-D pipeline settings

Step 5 uses the fixed-seed XCP-D profile and reads the seed from the preprocessing settings. The following options set paths for a new run. Existing runs keep the settings recorded in `$ADNI_WORK_DIR/Step05_postprocessing-XCP-D/<PTID>/.execution/Step05/xcpd.json`.

- `--license PATH` overrides the FreeSurfer license path recorded in Step 4B.
- `--templateflow PATH` selects a writable directory for XCP-D templates. Step 5 creates the default cache at `$ADNI_WORK_DIR/templateflow/` as needed.

<a id="resources"></a>

## Resources

Use these limits independently or together for a new run. Each limit applies to the whole batch.

- `--max-cpus 8` limits the total CPU budget to eight cores.
- `--max-memory-gib 32` limits the total memory budget to 32 GiB.
- `--max-jobs 2` lets the scheduler run up to two jobs concurrently.

For a new run, leave `--max-cpus` and `--max-memory-gib` commented to share the available CPUs and RAM across XCP-D jobs. The scheduler respects host, Docker, cgroup and Slurm limits, reserves 25% of memory for overhead and accounts for other workloads. It rechecks CPU, memory and disk space before starting each job.

For example, with 32 CPUs, 96 GiB of RAM and two pending pairs, the scheduler can allocate 16 CPUs and 36 GiB per container. The first pair runs alone to measure resource use. Retries reuse the saved per-job allocation. Each process uses one computational thread under the fixed-seed profile.

## Preview the run

Uncomment `--dry-run` in the [study command](../README.md#run) to check the inputs, preview job slots and identify the limiting resource without launching jobs. Comment it out to start processing. Use `--help` to print the command syntax and exit.

After all writers stop, [pack participant archives](../../README.md#archive-commands) for cohort review.

<a id="cleanup-work"></a>

## Remove temporary XCP-D files

[Step 5](../README.md#cleanup-work) keeps temporary files by default. With `--cleanup-xcpd-work`, Step 5 checks the session’s QC reports, execution records and output hashes as soon as its last run finishes. This frees space for other jobs while the cohort is still running. **Deletion is permanent.**

Step 5 removes a new work directory only when the successful attempt and its recorded `/job/work` mount match the paths planned before the run. On the host, each directory is recorded under participant Step 5 execution state. Earlier studies use `attempt-<number>/work/` inside the pair archive. A redirected path or an output linked to temporary files blocks cleanup.

Dry runs leave files in place. Repeat the full option when resuming to clean up new attempts. Step 5 keeps pre-existing work directories, attempts resumed from `prepared` or `running`, and previously completed, failed, partial or skipped attempts. It also keeps fMRIPrep files, TemplateFlow and shared caches. The final participant check verifies each successful run before publishing its subject output.

<a id="scripts"></a>

[Script roles, inputs and outputs](../code/README.md)

## Code relationships

Yellow nodes mark project scripts. Gray nodes mark data and external tools. Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

### XCP-D

The study command checks the Step 4B receipt and published files before scheduling XCP-D. Docker and Slurm share the run backend. The motion and Euler calculations adapt the [statMIND protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).

[![The Step 5 coordinator verifies the preprocessing receipt and starts the seeded XCP-D runner. The backend launches the container and writes QC reports.](../../../.github/diagrams/04_00_code_xcpd.png)](../../../.github/diagrams/04_00_code_xcpd.png)

[Mermaid source](../../../.github/diagrams/04_00_code_xcpd.mmd) · [Postprocessing coordinator](../code/xcpd_integrated_qc/_04_17_postprocessing.py) · [Receipt verification](../../support/pipeline/_preprocessed_pairs.py)

### Optional atlas analysis

[![Atlas extraction uses the catalog, optional frame and run mappings, and shared spatial checks. The coverage diagnostic reads the extraction results.](../../../.github/diagrams/04_00_code_atlas.png)](../../../.github/diagrams/04_00_code_atlas.png)

[Mermaid source](../../../.github/diagrams/04_00_code_atlas.mmd) · [Atlas code](../code/atlas_bold/)
