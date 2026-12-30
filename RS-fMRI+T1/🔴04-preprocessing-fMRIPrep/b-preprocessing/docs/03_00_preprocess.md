# Verified pairs and study recovery

<a id="input"></a><a id="input-paths"></a>

## Select the binding

[Run Step 4B](../README.md#run) with the study folder. The Step 4A Run command writes `Step04A_preparation/binding/07.binding-receipt.json`. For multiple bindings, use `--binding` with the intended receipt. Legacy studies may use `02-bids/binding/`.

- If several receipts exist without an active record, add `--binding "/path/to/07.binding-receipt.json"`. An explicit `--bids` must match the verified dataset.
- To process a subset, add `--pairs "/path/to/keys.txt"` on the first run. Use one verified `EPI_KEY` per line from the [Step 4A execution manifest](../../a-preparation/docs/02_08_verify_image_pairs.md).
- For a license outside the study folder, supply `--license "/path/to/license.txt"`. Check [installation and images](../../../🔴00-installation/docs/step4b_mriqc_fmriprep.md) first.

## Check the BIDS session

In this synthetic pair, EPI I901 was acquired on January 1 and T1w I902 on January 4. The two Image IDs identify one BIDS session even when the acquisition dates differ.

```text
Step03_BIDS/
└── sub-999S9999/ses-EPII901T1I902/
    ├── anat/sub-999S9999_ses-EPII901T1I902_T1w.{nii.gz,json}
    └── func/sub-999S9999_ses-EPII901T1I902_task-rest_bold.{nii.gz,json}
```

Step 4B schedules only pairs marked `PREPROCESSING_READY`. For a held pair, [review the Step 4A decision](../../a-preparation/docs/02_08_verify_image_pairs.md#read-the-decision). Editing a bound sidecar invalidates its recorded hash.

<a id="processing-order"></a>

## Follow one pair

The worker mounts an isolated copy of the verified files read-only at `/data`. When Step 4A recovered missing metadata, the worker uses the prepared BOLD or T1w sidecar from the binding folder. MRIQC and fMRIPrep use only this pair’s T1w, even if the same participant has other anatomical scans. Older studies retain their recorded session scheme.

Each container uses its own TemplateFlow defaults. Step 4B runs without a host cache mount or a `TEMPLATEFLOW_HOME` override.

[![MRIQC checks each eligible pair. fMRIPrep processes T1w and BOLD images, aligns them and publishes the verified outputs.](../../../../.github/diagrams/03_00_preprocessing.png)](../../../../.github/diagrams/03_00_preprocessing.png)

[Mermaid source](../../../../.github/diagrams/03_00_preprocessing.mmd) · [fMRIPrep 25.2.7 methods](https://fmriprep.org/en/25.2.7/workflows.html) · [NiPreps source](https://github.com/nipreps/fmriprep/tree/25.2.7)

<a id="resume"></a>

## Resume an interrupted run

Run the same command against the original study. Add `--dry-run` first to [preview resource limits](03_12_script_reference.md#resource-limits). The runner rechecks the receipt and EPI keys saved in `Step04B_preprocessing-fMRIPrep/cohort.json` and reuses the per-pair allocation. Use a fresh study for a different cohort.

- **Held at intake.** Check `Step04B_preprocessing-fMRIPrep/cases/I901/pair/processing/results/step5/intake_decisions.tsv` for `phase_supported_upstream` and `failed_checks`. A held pair stays outside the published set.
- **Failed attempt.** Inspect the latest `run.json` and `console.log` under the case’s `pair/processing/logs/`. Correct the failure before retrying. If the cache signature differs, preserve the cache and check the recorded inputs and settings before starting a fresh study. The worker checks completed stages and retries a failed stage.
- **Uncertain container state.** Check Docker and the attempt log before starting another worker. A running or unresolved record stops a retry. Preserve the lock, logs and cache while investigating. The [queue service](../../../support/workflow/_00_07_queue_service.py) uses the [session observer](../code/sessionwise_preprocessing/_03_05_observe_session.py) to recover a live container or a preserved exit receipt after losing its host runner.

<a id="pair-archives"></a>

## Locate the published pair

In `Step04B_preprocessing-fMRIPrep/preprocessed-pairs.json`, `acquisitions` records held and published cases. Only published pairs appear in `pairs`. Each `Step04B_preprocessing-fMRIPrep/results/<PTID>/<pair>/` link points to the case archive with `pair_metadata.json`, `mriqc/` and `fmriprep/`. The example pair is `EPII901T1I902`. Older date-based archives use `EPI_YYYYMMDD_MT1_YYYYMMDD`.

In `Step04B_preprocessing-fMRIPrep/derivatives/fmriprep/`, open the participant HTML index for each session’s original report and figures. Find functional data and T1w reconstructions under `sub-999S9999/ses-EPII901T1I902/{func,anat}/` and [FreeSurfer outputs](https://github.com/nipreps/fmriprep/blob/25.2.7/fmriprep/workflows/base.py) under `sourcedata/freesurfer/sub-999S9999_ses-EPII901T1I902/`.

The intake code uses the execution label in its internal `VISCODE` column. Its `identity_map.tsv` calls this a “BIDS date session”. For clinical joins, use the EPI Image ID and date in the verified Step 4A `records/mapping.tsv` file. Clinical codes such as `bl` or `m24` come from study records.

<a id="cleanup-work"></a>

## Remove intermediate files

By default, Step 4B keeps both work directories for reuse or [archiving with `--include-work`](../../../🔴06-archive-merge/docs/06_00_archive.md). To free space for the next job, choose one option when [starting Step 4B](../README.md#run). **Deletion is permanent.**

| Option | Work removed after each verified session |
| --- | --- |
| `--cleanup-fmriprep-work` | Only `work/fmriprep/<revision>/sub-<subject>/ses-<pair>/`. MRIQC work stays in place. |
| `--cleanup-work` | Both the fMRIPrep directory above and `work/mriqc/<revision>/sub-<subject>/ses-<pair>/`. |

Cleanup applies only to sessions published during this run. Repeat the option when resuming. Dry runs, failed jobs, held pairs and previously published sessions keep their work directories.

Each worker holds its session lock, verifies both execution records and compares published files with runtime outputs. Before removing any selected directory, it checks the recorded mount, inputs and cache signature.

Older bindings keep these caches under the case’s `pair/processing/work/`. A redirected path, an unverified cache or a derivative linked to the work directory blocks cleanup. Check the terminal for removed paths or warnings. Keep `Step04B_preprocessing-fMRIPrep/` and `Step04B_preprocessing-fMRIPrep/derivatives/fmriprep/` for Step 5, which has its own work directory. Cohort verification and image review remain separate.
