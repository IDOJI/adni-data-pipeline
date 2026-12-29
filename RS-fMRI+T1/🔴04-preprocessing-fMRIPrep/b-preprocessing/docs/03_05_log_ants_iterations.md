# ANTs registration logs

**This command starts fMRIPrep.** Use it once after [MRIQC](03_02_measure_image_quality.md) for a manual attempt. Skip it if a batch already owns that attempt.

## Run with iteration logging

The launcher checks the verified pair, reads the bare subject label from its YAML and passes the arguments after `--` to the seeded runner.

```sh
SUB=$(python -c 'import sys,yaml; case, = yaml.safe_load(open(sys.argv[1]))["runs"]; print(case["subject"])' "$CFG") &&
python 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/bids_identity/_02_22_prepare_seeded_pair.py check --config "$CFG" &&
python 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/diagnostics/_03_17_log_registration.py \
  --runner 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/_03_03_run_seeded_session.py -- \
  --config "$CFG" run --stage fmriprep --subject "$SUB"
```

## Inspect the trace

Open the attempt folder under `$CASE/logs/`. `ants_logging.json` stores the effective Docker command. `ants_iterations/` holds standard output, errors, iteration tables and progress records. Check the [fMRIPrep options](03_04_process_sessionwise.md#what-the-fmriprep-options-do) and [completion record](03_04_process_sessionwise.md#run-fmriprep) before reviewing motion.

The trace measures registration progress. Neither iteration counts nor timings establish image quality. [Esteban et al. (2019)](https://doi.org/10.1038/s41592-018-0235-4) · [Logging evidence](../../../support/docs/00_09_stage_evidence.md#stage-7-c)
