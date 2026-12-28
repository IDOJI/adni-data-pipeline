# Step 3 · Verify BOLD–T1w pairs

## Bind an existing dataset

Use the [Step 1 selection receipt](../../01-selection/README.md#results) and the original conversion records. For an external dataset without a pipeline conversion receipt, supply an independent CSV that links each original image to its converted NIfTI hash.

```sh
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" bind \
  --bids "/path/to/bids" --evidence "/path/to/conversion-hashes.csv"
```

The CSV needs `SOURCE_PTID`, `STUDY_DATE`, `MODALITY`, `SOURCE_IMAGE_ID` and `NIFTI_SHA256`. Keep it outside BIDS. Use `--selection` for a receipt stored elsewhere and `--binding-dir` only to choose a specific output folder.

## Read the decision

The binder checks both acquisition dates, Image IDs, series UIDs, source QC, NIfTI hashes and sidecars. It checks scanner manufacturer and field strength, compares model when available and verifies BOLD repetition time, phase encoding and slice timing.

In the folder printed by `bind`, open `04.epi-execution-manifest.csv` and review `READINESS_BLOCKERS` for each held pair. A `PREPROCESSING_READY` pair can enter [Step 4](../../04-preprocessing/README.md). Imaging and clinical review determine final inclusion.

[ADNI reference selection](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=434) · [BIDS specification paper](https://doi.org/10.1038/sdata.2016.44) · [Verification evidence](../../support/docs/00_09_stage_evidence.md#stage-5-d)
