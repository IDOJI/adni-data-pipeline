# Stage 9 — Clinical score merge

**What:** Join included imaging sessions to diagnosis and cognitive-score tables.

**Output:** A merged session CSV and clinical timeline/gap HTML plots.

## Run

From `RS-fMRI/`, after [setup](../../support/docs/installation.md). `--included` takes your reviewed session table. `--mastersheet` supplies its scan-to-visit links and `--dxsum` the diagnosis history. For the plots, point each score flag at the original clinical CSV for that instrument. The files written by the two commands go under `RESULTS/clinical/`.

```sh
python 06-quality-control/clinical_imaging_merge/06_05_build_imaging_input.py \
  --included "$DATA/review/included_sessions.tsv" \
  --mastersheet "$RESULTS/qc/step5a/data/anchor_plus_dicom_nifti_struct.csv" \
  --dxsum "$DATA/LONI_download/clindata/DXSUM.csv" \
  --output "$RESULTS/clinical/included_sessions_merged.csv"
python 06-quality-control/clinical_imaging_merge/06_10_plot_clinical_visits.py \
  --imaging "$RESULTS/clinical/included_sessions_merged.csv" \
  --adas "$DATA/LONI_download/clindata/ADAS.csv" \
  --mmse "$DATA/LONI_download/clindata/MMSE.csv" \
  --cdr "$DATA/LONI_download/clindata/CDR.csv" \
  --dxsum "$DATA/LONI_download/clindata/DXSUM.csv" \
  --moca "$DATA/LONI_download/clindata/MOCA.csv" \
  --save-merged "$RESULTS/clinical/merged_sessions.csv" \
  --output "$RESULTS/clinical/timeline.html" --hist-output "$RESULTS/clinical/gaps.html" \
  --combined-output "$RESULTS/clinical/combined.html"
```

Use [9.A](../validate_clinical/README.md) for scan-date diagnosis validation and [9.B](../validate_inclusion/README.md) for the final eligibility gate.

## Evidence and limits

Sources: [ADNI VISCODE answer](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=2126); [ADNI imaging–diagnosis answer](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=2401); [Rutherford et al. (2026)](https://doi.org/10.21203/rs.3.rs-11132707/v1). The [Stage 9 evidence record](../../support/docs/stage_evidence.md#stage-9) identifies the relevant answer/section and separates direct evidence from project policy and engineering controls. These references do not certify the current configuration or any individual image as analysis-ready.
