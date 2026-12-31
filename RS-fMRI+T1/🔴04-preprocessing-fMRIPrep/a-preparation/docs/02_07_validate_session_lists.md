# Check visit-based session lists

## Validate retained visits

Use this optional check for a `final_heuristics.tsv` with `Subject_ID` and `VISCODE` values such as `bl`, `m06` or `ses-M006`. For Image ID sessions, use [pair verification](02_08_verify_image_pairs.md).

```sh
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/a-preparation/code/optional/02_19_validate_handoff.py" \
  --input "/path/to/final_heuristics.tsv" \
  --source-qc "$ADNI_WORK_DIR/Step01_selection/2.selected-data/source-qc" --require-confirmed-qc \
  --output-dir "$ADNI_WORK_DIR/Step04A_preparation/session-lists"
```

## Check the session lists

Use a new output directory. Check `handoff.json` for counts and `source_qc_audit.tsv` for exclusions. The command writes `mriqc_subjects.csv`, `retained_subjects.csv`, `mriqc_sessions.csv` and `valid_sessions.tsv`.

With `--source-qc`, the script checks BOLD identity and excludes blocked scans. Add `--require-confirmed-qc` to exclude pending grades as well. This check covers BOLD visits only. A T1w reference requires separate image verification.

[ADNI visit codes](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=2126) · [Handoff evidence](../../../support/docs/00_09_stage_evidence.md#stage-5-c)
