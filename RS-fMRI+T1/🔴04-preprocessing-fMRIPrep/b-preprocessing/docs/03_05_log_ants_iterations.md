# ANTs registration logs

**This command starts fMRIPrep.** Use it once after [MRIQC](03_02_measure_image_quality.md) for a manual attempt. Skip it if a batch already owns that attempt.

## Run with iteration logging

The launcher checks the pair and forwards arguments after `--`.

```sh
SUB=$(python -c 'import sys,yaml; case, = yaml.safe_load(open(sys.argv[1]))["runs"]; print(case["subject"])' "$CFG") &&
python 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/optional/sessionwise/02_22_prepare_seeded_pair.py check --config "$CFG" &&
python 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/optional/diagnostics/03_17_log_registration.py \
  --runner 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/optional/sessionwise/03_03_run_seeded_session.py -- \
  --config "$CFG" run --stage fmriprep --subject "$SUB"
```

## Inspect the trace

Under `$CASE/logs/`, check `ants_logging.json` for the Docker command and `ants_iterations/` for traces. Verify [options](03_04_process_sessionwise.md#what-the-fmriprep-options-do) and [completion](03_04_process_sessionwise.md#run-fmriprep).

The trace measures registration progress. Neither iteration counts nor timings establish image quality. [Esteban et al. (2019)](https://doi.org/10.1038/s41592-018-0235-4) · [Logging evidence](../../../support/docs/00_09_stage_evidence.md#stage-7-c)
