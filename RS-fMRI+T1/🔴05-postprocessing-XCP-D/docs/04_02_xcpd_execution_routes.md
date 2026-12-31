# XCP-D on published pairs

Use the [study command](../README.md#run) for a standard study. If several acquisitions share a dated output, select the reviewed EPI keys at [Step 4B](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/README.md#run) using `--pairs` with one verified key per line. Step 5 processes the resulting handoff.

For the optional manual route, start with a [published sessionwise pair](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_04_process_sessionwise.md#publish-the-completed-pair) or [batch output](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_09_run_local_batch.md). The runner checks BOLD, confounds, MRIQC measures, FreeSurfer evidence and execution receipts. The [volume aCompCor route](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_06_run_volume_profile.md) omits the FreeSurfer reconstruction required for Euler QC. Use its separate XCP-D workflow.

## Configure a manual run

Work from `RS-fMRI+T1/` with the [manual paths](../../🔴00-installation/docs/00_02_manual_setup.md#paths-for-a-manual-run). Set `RESULTS` to the private root containing `results/` and `runs/`. For a batch runtime, use `XCFG="$RESULTS/config/xcpd.json"`. For an existing manual setup, reuse its configuration. For a new manual pair, create a writable XCP-D cache directory and a private [seeded profile](../code/xcpd_linc.seeded.example.json) once.

```sh
export XCFG="$RESULTS/xcpd.json"
mkdir -p "$RESULTS/templateflow" &&
python - <<'PY'
import json, os
from pathlib import Path
import yaml

cfg = json.loads(Path("🔴05-postprocessing-XCP-D/code/xcpd_linc.seeded.example.json").read_text())
batch = json.loads(Path("🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/local_batch.seeded.example.json").read_text())
prep = yaml.safe_load(Path(os.environ["CFG"]).read_text())
cfg.update(root=os.environ["RESULTS"], license=prep["freesurfer_license"],
           templateflow=str(Path(os.environ["RESULTS"]) / "templateflow"),
           random_seed=prep["random_seed"], resources=batch["xcpd_resources"])
with Path(os.environ["XCFG"]).open("x") as f:
    json.dump(cfg, f, indent=2)
PY
```

The manual batch settings use `--nprocs 2 --omp-nthreads 1 --mem-mb 4000` with a 16 GiB container limit. The runner passes `--random-seed 1123` by default and supplies the master seed in a [read-only TOML](../../support/workflow/_seed_policy.py). It mounts `--fs-license-file /license.txt`, uses `--work-dir /job/work` and sets `--stop-on-first-crash --notrack`. [Docker options](../../🔴00-installation/docs/00_02_manual_setup.md#read-a-docker-preview)

## Preview and run

Keep one processing owner per root. The [seeded runner](../code/xcpd_integrated_qc/_04_01_seeded_xcpd.py) checks paths and the installed XCP-D version before preparing candidate runs.

```sh
xcpd_run() {
  python 🔴05-postprocessing-XCP-D/code/xcpd_integrated_qc/_04_01_seeded_xcpd.py --config "$XCFG" "$@"
}
xcpd_run preflight && xcpd_run dry-run
```

Open the `mapping` path printed by the preview, `postprocessing/<config-id>/dry_run.json`. Expect one candidate per eligible run. Check the `bids_filter` and the `command` arguments after `/input /job/derivatives participant`. For zero candidates, inspect the pair’s `s10/<config-id>/pre_qc.json` and the controller’s `events.jsonl`. [XCP-D options](04_01_denoise_and_check_results.md#what-the-xcp-d-options-do)

Run the first candidate and collect results. The manual runner keeps validated images under each attempt’s `derivatives/`.

```sh
xcpd_run pilot && xcpd_run collect
```

Check [run-level evidence](04_01_denoise_and_check_results.md#verify) and `postprocessing/<config-id>/final_qc_master.tsv`. After pilot validation, use `xcpd_run once` for current pairs or `xcpd_run watch` for arriving pairs. Run `xcpd_run collect` again to refresh summaries.

## Finalize manual imaging QC

Stop the watcher. Check the complete cohort and resolve all visual reviews before finalizing with the reviewed MRIQC flags.

```sh
xcpd_run finalize --cohort-complete --mriqc-flags "$DATA/Step07_quality-control/cohort-mriqc-flags.tsv"
```

Use `final_included_runs.tsv` and `clinical_scan_links.tsv` from the same `finalizations/<timestamp>/` for [clinical validation](../../🔴07-quality-control/docs/06_04_validate_clinical_matches.md). Repeat validation whenever the imaging list changes. For [study-level clinical checks](../../🔴07-quality-control/README.md), existing evidence can be supplied with `--final-qc`, `--source-qc` and `--scan-links` for the finalized master table, source QC directory and audited image-date links with ages.

## Separate execution paths

The seeded runner uses Docker. The [standalone backend](../code/xcpd_integrated_qc/_04_02_run_xcpd.py) offers a `slurm` action that exports an array for [manual cluster review](../code/xcpd_integrated_qc/04_04_slurm_task.py). Cluster execution and CIFTI require separate validation.

Raw ZIP staging, live preprocessing queues, conversion of flat derivatives to verified pairs and automatic intersection of source, duration and clinical criteria require separate workflows. Preserve original pair receipts and metadata.
