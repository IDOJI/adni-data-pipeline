# Step 3 inputs and study recovery

<a id="input"></a><a id="input-paths"></a>

## Select the dataset

[Run Step 4B](../README.md#run) with the study folder or its [Step 3 dataset](../../../🔴03-bids/README.md#output). Step 4B checks session paths, Image IDs and hashes.

- **Step 3 only** · Use `--bids` if the study has multiple datasets. Step 4B verifies the participant records against their mappings and reads the ADNI phase when available.
- **Step 4A** · Step 4B searches the recorded folder, including numbered and older bindings, for one matching [receipt](../../a-preparation/docs/02_08_verify_image_pairs.md). Missing matches, incomplete preparation or changed hashes stop the run.
- **Multiple or external receipts** · Use `--binding` with the matching `07.binding-receipt.json`. Match any explicit `--bids` path.
- **Subset** · On the first run, use `--pairs` with one participant ID, BOLD date and Image ID per line, e.g. `999_S_9999:2020-01-01:I901234`.
- **Shared license** · Use `--license` with the file path. [Installation and images](../../../🔴00-installation/docs/step4b_mriqc_fmriprep.md)

The `--bids` path must point to the parent of the `sub-*` folders. If the input and output studies differ, supply the absolute input path. Step 4B does not search neighboring studies.

For a subset, keep each participant’s complete session folders and `sub-*_mapping.json`. Include `subject.json` for older two-file inputs. A participant-only copy can omit the root `dataset_description.json`. Step 4B creates a description inside each isolated input dataset for MRIQC and fMRIPrep. Keep the root files for a full BIDS export or a merged dataset with shared verification records.

## Check the BIDS session

The two Image IDs define one session even when acquisition dates differ.

```text
Step03_BIDS/
└── sub-999S9999/ses-EPII901234T1I902345/
    ├── anat/sub-999S9999_ses-EPII901234T1I902345_T1w.{nii.gz,json}
    └── func/sub-999S9999_ses-EPII901234T1I902345_task-rest_bold.{nii.gz,json}
```

Match both images, sidecars and reciprocal IDs to the participant mapping. Step 4A plans specify the NIfTI and JSON for each scan. Step 4B checks BOLD repetition time and rejects conflicting axes.

<a id="epi-correction"></a>

## Choose slice timing and EPI distortion correction

Both corrections default to `on`. fMRIPrep ignores field maps.

- `--slice-timing-correction on` requires valid `SliceTiming` for the slice axis and repetition time. Missing or invalid timing skips the pair. `off` passes `--ignore fieldmaps slicetiming`.
- `--epi-correction on` requests SyN for `PhaseEncodingDirection` values `i`, `i-`, `j`, `j-`, `k` or `k-`. An absent direction skips SyN. A malformed direction skips the pair. `--epi-correction off` disables SyN. [fMRIPrep 25.2.7 options](https://fmriprep.org/en/25.2.7/usage.html)

<a id="correction-table"></a>

### Direct Step 3 inputs and Excel entries

For otherwise eligible pairs, Step 4B reads the original JSON. An empty `SliceTiming` counts as missing.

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

Each image appears on at most one sheet. Slice timing takes priority. Missing `SeriesInstanceUID` is allowed. See the [image record](#epi-correction) for other exclusions.

### Image records

For a direct Step 3 run, open `Step04B_preprocessing-fMRIPrep/999_S_9999/images/I901234.json` for the batch, participant, session, paired T1w ID, dates, BOLD JSON hash and acquisition metadata. For a Step 4A run, follow the binding receipt recorded in the participant’s `.execution/Step04B/cohort.json`.

- `decision` · `preprocess` or `skipped`. See `reason` for omissions.
- `slice_timing_correction` and `epi_correction` · requested settings. Older records default to slice timing `on`.
- `sdc` · `syn` (requested), `none` (disabled or omitted) or `null` (skipped pair). Verify the actual method in the HTML report.
- `Step04B_preprocessing-fMRIPrep/<PTID>/.execution/Step04B/step3-inputs.json` · hashes for retries.

Keep each complete participant folder, including `.execution/`, until Step 6 has packed and verified the participant ZIPs.

<a id="missing-metadata-report"></a>

## Review missing metadata in Excel

Direct Step 3 runs write `<STEP_NAME>_❌fail/failed_scans.xlsx` beside the output folder before Docker starts if the [table](#correction-table) yields any rows. Each row lists the participant, Image IDs, dates, batch and reason.

Only missing metadata for enabled corrections qualifies. Dry runs write nothing. Retries reuse the selection. Each participant’s `<PTID>_preprocessing.json` lists the session outcomes. Each successful session has its own output folder. Held or skipped sessions have no successful output folder. Resume receipts and other execution state live under `$ADNI_WORK_DIR/Step04B_preprocessing-fMRIPrep/<PTID>/.execution/Step04B/`.

<a id="processing-order"></a>

## Follow one pair

Each container reads one isolated pair at `/data` and uses its own TemplateFlow defaults. If Step 3 lacks the ADNI phase, intake records `unknown` and checks acquisition settings. Strict upstream eligibility remains separate.

[![MRIQC checks each eligible pair. fMRIPrep processes T1w and BOLD images, aligns them and publishes the verified outputs.](../../../../.github/diagrams/03_00_preprocessing.png)](../../../../.github/diagrams/03_00_preprocessing.png)

[Mermaid source](../../../../.github/diagrams/03_00_preprocessing.mmd) · [fMRIPrep 25.2.7 methods](https://fmriprep.org/en/25.2.7/workflows.html) · [NiPreps source](https://github.com/nipreps/fmriprep/tree/25.2.7)

<a id="resume"></a>

## Resume an interrupted run

Retry the original command with the same corrections. Use `--dry-run` to [preview resources](03_12_script_reference.md#resource-limits). Step 4B checks its saved execution records under `$ADNI_WORK_DIR/Step04B_preprocessing-fMRIPrep/<PTID>/.execution/Step04B/` and reuses the recorded inputs. If a previous automatic run stopped while waiting for memory before any pair started, Step 4B can recalculate the allocation in the same folder. Once the first pair starts, retries reuse its allocation. Use a fresh study for new pairs, preparation or corrections.

- **Held** · Check the saved intake decision in the Step 4B execution records for `phase_supported_upstream` and `failed_checks`. Held pairs stay unpublished and have no successful session output folder.
- **Failed** · Check the latest `run.json` and `console.log` in the Step 4B execution records. Fix the cause before retrying. Preserve mismatched caches and verify inputs and settings.
- **Unresolved** · Check Docker and the attempt log. Keep locks, logs and caches. The [queue](../../../support/workflow/_00_07_queue_service.py) uses the [observer](../code/internal/sessionwise_preprocessing/_03_05_observe_session.py) to recover live containers or exit receipts.

<a id="pair-archives"></a>

## Locate the published pair

Each participant folder is named by PTID and contains `<PTID>_preprocessing.json`. Earlier runs continue to use `subject.json`. Keep the existing name and contents for verification and retries. The following example shows a published pair.

```text
Step04B_preprocessing-fMRIPrep/
└── 999_S_9999/
    ├── 999_S_9999_preprocessing.json
    ├── images/I901234.json              # Direct Step 3 run only
    └── sessions/EPII901234T1I902345/
        ├── pair_metadata.json
        ├── mriqc/
        └── fmriprep/
            ├── sub-999S9999.html
            └── sub-999S9999/ses-EPII901234T1I902345/
```

`<PTID>_preprocessing.json` records participant-level status and session outcomes. Only successful pairs have a `sessions/<pair>/` output. The pair key combines both Image IDs. `fmriprep/` contains the session’s BIDS derivatives and report, including anatomical, functional and [FreeSurfer outputs](https://github.com/nipreps/fmriprep/blob/25.2.7/fmriprep/workflows/base.py). Internal receipts, logs, locks, caches and resource schedules stay inside the participant folder under `$ADNI_WORK_DIR/Step04B_preprocessing-fMRIPrep/<PTID>/.execution/Step04B/`.

For clinical joins, use the Step 3 EPI Image ID and date. Intake `VISCODE` holds the execution label. Get clinical codes from study records.

<a id="cleanup-work"></a>

## Remove intermediate files

Step 4B keeps work files for reuse or [archiving with `--include-work`](../../../🔴06-archive-merge/docs/06_00_archive.md) by default. **Deletion is permanent.** Choose one option when [starting Step 4B](../README.md#run).

| Option | Work removed after each verified session |
| --- | --- |
| `--cleanup-fmriprep-work` | Only `work/fmriprep/<revision>/sub-<subject>/ses-<pair>/`. MRIQC work stays in place. |
| `--cleanup-work` | Both the fMRIPrep directory above and `work/mriqc/<revision>/sub-<subject>/ses-<pair>/`. |

Only newly published sessions qualify. Repeat the flag on retries. Dry runs, failures, holds and earlier publications retain their work files.

Under the session lock, workers check records, outputs, mounts, inputs and cache signatures. Redirected paths, unverified caches and linked derivatives block deletion. Older bindings use `pair/processing/work/`. Check terminal warnings and keep the subject output and participant execution state for Step 5 and Step 6 packing.
