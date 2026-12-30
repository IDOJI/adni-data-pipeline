# Step 3 inputs and study recovery

<a id="input"></a><a id="input-paths"></a>

## Select the dataset

[Run Step 4B](../README.md#run) with a study folder containing one [Step 3 dataset](../../../🔴03-bids/README.md#output). You can also pass the `Step03_BIDS/` path directly. Step 4B checks the session paths, Image IDs and file hashes before preprocessing.

- Use `--bids "/path/to/Step03_BIDS"` to select a specific dataset. With no Step 4A records, Step 4B reads the participant mappings and image files directly from Step 3.
- For a new run, Step 4B looks for a matching receipt in the recorded Step 4A folder, including numbered bindings and earlier study layouts. With a single match, it uses the [approved pairs](../../a-preparation/docs/02_08_verify_image_pairs.md) and checks the source and prepared hashes. A missing match, incomplete preparation or changed file stops the run.
- Use `--binding "/path/to/07.binding-receipt.json"` to choose among several matching receipts or to use a separate binding directory outside the study. A supplied `--bids` must match the receipt.
- For a subset, supply `--pairs "/path/to/keys.txt"` on the first run. Write one key per line, such as `999_S_9999:2020-01-01:I901234`, using the participant ID, BOLD acquisition date and BOLD Image ID.
- A retry uses the original input list or receipt. To apply a later Step 4A preparation, start a new preprocessing run in a separate study.
- For a license outside the study folder, supply `--license "/path/to/license.txt"`. Check [installation and images](../../../🔴00-installation/docs/step4b_mriqc_fmriprep.md) first.

## Check the BIDS session

In this synthetic pair, EPI I901 was acquired on January 1 and T1w I902 on January 4. The two Image IDs identify one BIDS session even when the acquisition dates differ.

```text
Step03_BIDS/
└── sub-999S9999/ses-EPII901T1I902/
    ├── anat/sub-999S9999_ses-EPII901T1I902_T1w.{nii.gz,json}
    └── func/sub-999S9999_ses-EPII901T1I902_task-rest_bold.{nii.gz,json}
```

The participant mapping must agree with the original image files, sidecars and reciprocal Image IDs. With Step 4A, each execution plan identifies the Step 3 NIfTI and the JSON to use for that scan. A changed hash stops the run. Step 4B checks the BOLD repetition time and rejects conflicting acquisition axes with either correction setting.

<a id="epi-correction"></a>

## Choose slice timing and EPI distortion correction

With `--slice-timing-correction on` (default), Step 4B checks BOLD `SliceTiming` against the slice axis and repetition time. Missing, empty or invalid timing skips the pair before MRIQC. With `--slice-timing-correction off`, fMRIPrep receives `--ignore fieldmaps slicetiming` and Step 4B leaves the original JSON unchanged.

With `--epi-correction on` (default), Step 4B requests fieldmap-less SyN only for a valid BOLD `PhaseEncodingDirection` (`i`, `i-`, `j`, `j-`, `k` or `k-`). An absent direction skips SyN for that session. A malformed direction or contradictory axis skips the pair. With `--epi-correction off`, all eligible sessions run without SyN. Both settings ignore field maps. [fMRIPrep 25.2.7 options](https://fmriprep.org/en/25.2.7/usage.html)

<a id="correction-table"></a>

### Direct Step 3 inputs and Excel entries

The first two columns show `--slice-timing-correction` and `--epi-correction`. Step 4B reads the Step 3 JSON files unchanged. Both correction options default to `on`. The table assumes the pair passes all other input checks. An empty `SliceTiming` array counts as missing.

| Slice timing | EPI correction | Missing BOLD metadata | Preprocessing decision | Excel worksheet |
|---|---|---|---|---|
| `on` | `on` | `SliceTiming` only or both fields | Skip the pair before MRIQC | **Preprocessing Skipped** |
| `on` | `on` | `PhaseEncodingDirection` only | Continue without SyN | **EPI Correction Skipped** |
| `on` | `on` | Neither field | Request both corrections | No entry |
| `on` | `off` | `SliceTiming` only or both fields | Skip the pair before MRIQC | **Preprocessing Skipped** |
| `on` | `off` | `PhaseEncodingDirection` only or neither field | Request slice timing correction only | No entry |
| `off` | `on` | `PhaseEncodingDirection` only or both fields | Continue without either correction | **EPI Correction Skipped** |
| `off` | `on` | `SliceTiming` only or neither field | Request SyN only | No entry |
| `off` | `off` | Any combination | Continue without either correction | No entry |

Each image appears on at most one worksheet. If both fields are missing, Step 4B checks whether slice timing is required first. A pair skipped before MRIQC never appears on the EPI correction worksheet.

A missing `SeriesInstanceUID` on either image is allowed. Step 4B checks Image IDs, pairing and file hashes against the participant mapping. Invalid timing when required, a malformed phase direction or conflicting axes can exclude a pair. Check the [BOLD image record](#epi-correction) for these exclusions.

### Image records

For a direct Step 3 run, open `Step04B_preprocessing-fMRIPrep/images/I901234.json` for BOLD image I901234. The file includes the batch, participant, session, paired T1w Image ID, dates, BOLD JSON hash, slice timing and phase-encoding direction.

- `decision` records whether the pair enters preprocessing (`preprocess`) or is skipped (`skipped`).
- `slice_timing_correction` and `epi_correction` record the requested settings. Older image records with no slice timing option used `on`. `sdc` is `syn` for a SyN request, `none` for preprocessing without correction or `null` for a skipped pair. `reason` explains a skip or omitted correction.
- `step3-inputs.json` records the file hashes for retries. To confirm what fMRIPrep applied, read the session HTML report.

The [Step 6 cohort merge](../../../🔴06-archive-merge/docs/06_00_archive.md#merge-into-a-fresh-cohort) restores these files under `cohort/03-imaging/images/`.

<a id="missing-metadata-report"></a>

## Review missing metadata in Excel

For direct Step 3 runs, Step 4B writes `<STEP_NAME>_❌fail/failed_scans.xlsx` beside the selected output folder only when at least one row qualifies. Each row identifies the participant, EPI and T1w Image IDs, acquisition dates, batch and reason.

Use the [decision table](#correction-table) to identify the worksheet for each image. Disabled corrections, malformed values and other input failures do not create rows.

The workbook records input decisions before Docker starts. Check `preprocessed-pairs.json` for published results. A dry run writes nothing. A retry reuses the original selection without adding duplicate rows.

<a id="processing-order"></a>

## Follow one pair

The worker mounts an isolated copy of the selected files read-only at `/data`. MRIQC and fMRIPrep use only this pair’s T1w, even if the same participant has other anatomical scans. The session intake checks acquisition settings. When Step 3 lacks the ADNI study phase, the worker records `unknown` and uses the acquisition checks for preprocessing. The strict upstream decision remains separate.

Each container uses its own TemplateFlow defaults. Step 4B runs without a host cache mount or a `TEMPLATEFLOW_HOME` override.

[![MRIQC checks each eligible pair. fMRIPrep processes T1w and BOLD images, aligns them and publishes the verified outputs.](../../../../.github/diagrams/03_00_preprocessing.png)](../../../../.github/diagrams/03_00_preprocessing.png)

[Mermaid source](../../../../.github/diagrams/03_00_preprocessing.mmd) · [fMRIPrep 25.2.7 methods](https://fmriprep.org/en/25.2.7/workflows.html) · [NiPreps source](https://github.com/nipreps/fmriprep/tree/25.2.7)

<a id="resume"></a>

## Resume an interrupted run

Run the same command against the original study. Add `--dry-run` first to [preview resource limits](03_12_script_reference.md#resource-limits). The runner rechecks the input record and EPI keys saved in `Step04B_preprocessing-fMRIPrep/cohort.json` and reuses the per-pair allocation. Keep both original correction settings. Use a fresh study for a different cohort or correction setting.

- **Held at intake.** Check `Step04B_preprocessing-fMRIPrep/cases/I901/pair/processing/results/step5/intake_decisions.tsv` for `phase_supported_upstream` and `failed_checks`. A held pair stays outside the published set.
- **Failed attempt.** Inspect the latest `run.json` and `console.log` under the case’s `pair/processing/logs/`. Correct the failure before retrying. If the cache signature differs, preserve the cache and check the recorded inputs and settings before starting a fresh study. The worker checks completed stages and retries a failed stage.
- **Uncertain container state.** Check Docker and the attempt log before starting another worker. A running or unresolved record stops a retry. Preserve the lock, logs and cache while investigating. The [queue service](../../../support/workflow/_00_07_queue_service.py) uses the [session observer](../code/sessionwise_preprocessing/_03_05_observe_session.py) to recover a live container or a preserved exit receipt after losing its host runner.

<a id="pair-archives"></a>

## Locate the published pair

In `Step04B_preprocessing-fMRIPrep/preprocessed-pairs.json`, `acquisitions` records held and published cases. Only published pairs appear in `pairs`. Each `Step04B_preprocessing-fMRIPrep/results/<PTID>/<pair>/` link points to the case archive with `pair_metadata.json`, `mriqc/` and `fmriprep/`. The example pair is `EPII901T1I902`. Older date-based archives use `EPI_YYYYMMDD_MT1_YYYYMMDD`.

In `Step04B_preprocessing-fMRIPrep/derivatives/fmriprep/`, open the participant HTML index for each session’s original report and figures. Find functional data and T1w reconstructions under `sub-999S9999/ses-EPII901T1I902/{func,anat}/` and [FreeSurfer outputs](https://github.com/nipreps/fmriprep/blob/25.2.7/fmriprep/workflows/base.py) under `sourcedata/freesurfer/sub-999S9999_ses-EPII901T1I902/`.

The intake code uses the execution label in its internal `VISCODE` column. For clinical joins, use the EPI Image ID and date in the Step 3 participant mapping. Clinical codes such as `bl` or `m24` come from study records.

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
