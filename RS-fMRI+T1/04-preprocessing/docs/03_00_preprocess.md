# Verified pairs and study recovery

<a id="input"></a><a id="input-paths"></a>

## Select the binding

[Run Step 4](../README.md#run) with the study folder. Step 3 records the active binding in `02-bids/current.json`. Run `bind` after each new conversion. The default receipt is `02-bids/binding/07.binding-receipt.json`.

- If several receipts exist without an active record, add `--binding "/path/to/07.binding-receipt.json"`. An explicit `--bids` must match the verified dataset.
- To process a subset, add `--pairs "/path/to/keys.txt"` on the first run. Use one verified `EPI_KEY` per line from the [Step 3 execution manifest](../../03-bids/docs/02_08_verify_image_pairs.md).
- For a license or populated cache outside the study folder, supply `--license "/path/to/license.txt"` or `--templateflow "/path/to/templateflow"`. Check [installation and images](../../00-installation/docs/00_01_software.md#docker-images) first.

## Check the BIDS session

In this synthetic pair, EPI I901 was acquired on January 1 and T1w I902 on January 4. The two Image IDs identify one BIDS session even when the acquisition dates differ.

```text
bids/
└── sub-999S9999/ses-EPII901T1I902/
    ├── anat/sub-999S9999_ses-EPII901T1I902_T1w.{nii.gz,json}
    └── func/sub-999S9999_ses-EPII901T1I902_task-rest_bold.{nii.gz,json}
```

A missing or invalid BOLD `PhaseEncodingDirection` keeps the pair out of the execution plan. Look up both Image IDs and the `Skipped` entry in `metadata/pipeline_errors.xlsx`. To [request Mayo recovery](../../03-bids/docs/02_00_prepare_bids.md#restore-a-missing-phase-encoding-direction), convert to a fresh destination and bind again. Editing a bound sidecar invalidates its recorded hash.

<a id="processing-order"></a>

## Follow one pair

The worker mounts an isolated copy of the verified files read-only at `/data`. MRIQC and fMRIPrep use only this pair’s T1w, even if the same participant has other anatomical scans. Older studies retain their recorded session scheme.

[![MRIQC checks each eligible pair. fMRIPrep processes T1w and BOLD images, aligns them and publishes the verified outputs.](../../../.github/diagrams/03_00_preprocessing.png)](../../../.github/diagrams/03_00_preprocessing.png)

[Mermaid source](../../../.github/diagrams/03_00_preprocessing.mmd) · [fMRIPrep 25.2.7 methods](https://fmriprep.org/en/25.2.7/workflows.html) · [NiPreps source](https://github.com/nipreps/fmriprep/tree/25.2.7)

<a id="resume"></a>

## Resume an interrupted run

Run the same command against the original study. Add `--dry-run` first to [preview resource limits](03_12_script_reference.md#resource-limits). The runner rechecks the receipt and EPI keys saved in `03-imaging/cohort.json` and reuses the per-pair allocation. Use a fresh study for a different cohort.

- **Held at intake.** Check `03-imaging/cases/I901/pair/processing/results/step5/intake_decisions.tsv` for `phase_supported_upstream` and `failed_checks`. A held pair stays outside the published set.
- **Failed attempt.** Inspect the latest `run.json` and `console.log` under the case’s `pair/processing/logs/`. Correct the failure before retrying. If the cache signature differs, preserve the cache and check the recorded inputs and settings before starting a fresh study. The worker checks completed stages and retries a failed stage.
- **Uncertain container state.** Check Docker and the attempt log before starting another worker. A running or unresolved record stops a retry. Preserve the lock, logs and cache while investigating. The [queue service](../../support/workflow/_00_07_queue_service.py) uses the [session observer](../code/sessionwise_preprocessing/_03_05_observe_session.py) to recover a live container or a preserved exit receipt after losing its host runner.

<a id="pair-archives"></a>

## Locate the published pair

In `03-imaging/preprocessed-pairs.json`, `acquisitions` records held and published cases. Only published pairs appear in `pairs`. Each `03-imaging/results/<PTID>/<pair>/` link points to the case archive with `pair_metadata.json`, `mriqc/` and `fmriprep/`. The example pair is `EPII901T1I902`. Older date-based archives use `EPI_YYYYMMDD_MT1_YYYYMMDD`.

In `derivatives/fmriprep/`, open the participant HTML index for each session’s original report and figures. Find functional data and T1w reconstructions under `sub-999S9999/ses-EPII901T1I902/{func,anat}/` and [FreeSurfer outputs](https://github.com/nipreps/fmriprep/blob/25.2.7/fmriprep/workflows/base.py) under `sourcedata/freesurfer/sub-999S9999_ses-EPII901T1I902/`.

The intake code uses the execution label in its internal `VISCODE` column. Its `identity_map.tsv` calls this a “BIDS date session”. For clinical joins, use the EPI Image ID and date in `metadata/bids_session_mapping.tsv` with Step 1 visit evidence. Clinical codes such as `bl` or `m24` come from study records.

<a id="cleanup-work"></a>

## Remove intermediate files

**`--cleanup-work` permanently deletes each newly published session’s MRIQC and fMRIPrep work directories.** The default keeps them. Repeat the option on resume to clean up newly completed sessions. Omit it to reuse caches or [archive them with `--include-work`](../../support/docs/00_20_archive.md).

Before the cohort finishes, each worker holds its session lock, checks both execution records and compares published files with runtime outputs. It verifies the recorded commands, inputs and cache signatures before deleting only the following directories.

```text
work/mriqc/<revision>/sub-<subject>/ses-<pair>/
work/fmriprep/<revision>/sub-<subject>/ses-<pair>/
```

Older bindings keep these caches under the case’s `pair/processing/work/`. A redirected path, an unverified cache or a derivative linked to the work directory blocks cleanup. Check the terminal for removed paths or warnings. Keep `03-imaging/` and `derivatives/fmriprep/` for Step 5, which has its own work directory. Cohort verification and image review remain separate.
