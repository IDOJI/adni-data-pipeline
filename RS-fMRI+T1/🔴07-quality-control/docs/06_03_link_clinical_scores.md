# Plot clinical visits

## Prepare imaging dates

For Image ID sessions, save `Step01_selection/1.clinical-data/imaging-visits.csv` with `sub`, `ses`, `Subject_ID`, `Scan_Date` and `DIAGNOSIS`, then [plot the visits](#plot-clinical-visits).

### Link visit labels to dates

Use the linker only for visit-based sessions. Supply a reviewed `included_sessions.tsv` with `sub` and `ses`. The linker converts `ses-M000` and `ses-M006` to `bl` and `m06`.

Prepare `scan-visits.csv` with `Subject_ID`, `VISCODE` and `Scan_Date`. Keep one verified scan date per subject and visit. The diagnosis table needs `RID`, `EXAMDATE` and `DIAGNOSIS`.

```sh
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴07-quality-control/code/06_05_build_imaging_input.py" \
  --included "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/included_sessions.tsv" \
  --mastersheet "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/scan-visits.csv" \
  --dxsum "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/DXSUM.csv" \
  --output "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/imaging-visits.csv"
```

## Plot clinical visits

The plot uses `PTID`, `VISCODE2` and `EXAMDATE` from DXSUM. Add `--adas`, `--mmse`, `--cdr` or `--moca` with the corresponding score CSVs. Each needs `PTID`, `VISCODE2` and `VISDATE`.

```sh
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴07-quality-control/code/06_10_plot_clinical_visits.py" \
  --imaging "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/imaging-visits.csv" \
  --dxsum "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/DXSUM.csv" \
  --output "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/timeline.html" \
  --hist-output "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/gaps.html" \
  --combined-output "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/combined.html"
```

The timeline uses a 180-day matching window by default. For cohort decisions, use the [clinical eligibility checks](06_05_audit_eligibility.md).

[ADNI visit codes](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=2126) · [Diagnosis dates](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=2401) · [Clinical evidence](../../support/docs/00_09_stage_evidence.md#stage-9)
