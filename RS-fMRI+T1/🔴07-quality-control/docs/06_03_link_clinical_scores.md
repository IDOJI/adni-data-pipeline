# Plot clinical visits

## Prepare imaging dates

For Image ID sessions, save `Step01_selection/1.clinical-data/imaging-visits.csv` with `sub`, `ses`, `Subject_ID`, `Scan_Date` and `DIAGNOSIS`, then [plot the visits](#plot-clinical-visits).

### Link visit labels to dates

For visit labels only, supply reviewed `included_sessions.tsv` with `sub` and `ses`. The linker maps `ses-M000` to `bl` and `ses-M006` to `m06`.

Use one verified date per subject and visit.

| Input | Columns |
|---|---|
| `scan-visits.csv` | `Subject_ID`, `VISCODE`, `Scan_Date` |
| `DXSUM.csv` | `RID`, `EXAMDATE`, `DIAGNOSIS` |

```sh
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴07-quality-control/code/optional/clinical_review/06_05_build_imaging_input.py" \
  --included "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/included_sessions.tsv" \
  --mastersheet "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/scan-visits.csv" \
  --dxsum "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/DXSUM.csv" \
  --output "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/imaging-visits.csv"
```

## Plot clinical visits

Plot inputs · DXSUM with `PTID`, `VISCODE2`, `EXAMDATE`. Optional `--adas`, `--mmse`, `--cdr` or `--moca` CSVs need `PTID`, `VISCODE2`, `VISDATE`.

```sh
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴07-quality-control/code/optional/clinical_review/06_10_plot_clinical_visits.py" \
  --imaging "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/imaging-visits.csv" \
  --dxsum "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/DXSUM.csv" \
  --output "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/timeline.html" \
  --hist-output "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/gaps.html" \
  --combined-output "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/combined.html"
```

Default plot window · 180 days. Use the [eligibility audit](06_05_audit_eligibility.md) for cohort decisions.

[ADNI visit codes](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=2126) · [Diagnosis dates](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=2401) · [Clinical evidence](../../support/docs/00_09_stage_evidence.md#stage-9)
