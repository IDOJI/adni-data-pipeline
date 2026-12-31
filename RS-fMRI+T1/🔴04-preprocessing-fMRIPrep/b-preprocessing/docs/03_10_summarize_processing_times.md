# Processing times and retries

## Summarize execution records

From `RS-fMRI+T1/`, set `RESULTS` to the [manual results folder](../../../🔴00-installation/docs/00_02_manual_setup.md#paths-for-a-manual-run) or batch root. Outputs under `timing/` include `attempts.tsv`, `cases.tsv`, `summary.json` and `*.display.tsv`.

```sh
python 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/optional/diagnostics/03_19_export_processing_times.py --root "$RESULTS"
```

Use `--archive-root "$DATA/archive"` for archived receipts or `--watch --interval 30` to refresh. Sessionwise and XCP-D runners refresh automatically. Preprocessing sums MRIQC and fMRIPrep retries. XCP-D has a separate total. Wall time includes waiting.

<a id="automatic-processing-durations"></a><a id="stage-7d--processing-time-summary"></a><a id="evidence-and-limits"></a>

## Container observer

Use a single observer with Docker access for a managed runtime containing `continuous5/settings.json`. Set `ADNI_RUNTIME` to that runtime’s root. Choose `once` to reconcile historical jobs or `watch` before new launches to capture terminal events.

```sh
python support/workflow/00_11_processing_timing.py --root "$ADNI_RUNTIME" once
python support/workflow/00_11_processing_timing.py --root "$ADNI_RUNTIME" watch
```

## Interpret elapsed time

The observer subtracts overlapping pauses and macOS sleep once from Docker elapsed time. It reports coverage, failures and successes separately. The fMRIPrep + XCP-D total includes retries. MRIQC has its own column. Missing stages stay null and QC skips retain their status.

## Find the observer reports

```text
$ADNI_RUNTIME/continuous5/timing/
├── attempts/<subject>/<stage>/<attempt-token>.json
├── subjects/<subject>.json
├── processing_times.csv
├── processing_times.raw.csv
├── observer_state.json
├── status.json
└── selftests/<container-id>.json
```

`processing_times.csv` displays elapsed hours, minutes and seconds. Use `processing_times.raw.csv` for numeric seconds in recorder 1.1.0 onward. Once the paired export has `results/export_manifest.json`, the observer adds `results/processing_time.json`, `processing_time.csv` and `processing_time.raw.csv`. JSON preserves attempt provenance and numeric and display values.

`recording_mode` distinguishes `automatic_terminal_event`, `existing_docker_state` and `historical_reconstruction`. Reconstructed driver timestamps can include observation delays or pauses.

## Check event coverage

The observer writes terminal events immediately and refreshes summaries on the next cycle. macOS uses `kern.sleeptime` and `kern.waketime` when available. Reconnects replay events. `adni-timing-selftest-*` containers labeled `adni.processing_timing.selftest=true` test delivery separately.

[Timing tests](../../../support/tests/) · [fMRIPrep methods](https://doi.org/10.1038/s41592-018-0235-4) · [XCP-D methods](https://doi.org/10.1162/imag_a_00257) · [Timing evidence](../../../support/docs/00_09_stage_evidence.md#stage-7-d)
