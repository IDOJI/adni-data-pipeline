# Verify BOLD–T1w pairs

## Bind an existing dataset

For a current Step 3 dataset, pass `--bids` with the complete folder. Step 4A reads the selected scan and QC records from each `sub-*_mapping.json` or its legacy `subject.json`. It indexes the verified evidence in `binding/records/` and writes repaired copies and `preparation.json` under `binding/metadata/`.

For a dataset assembled from complete participant folders, pass the study folder and `--bids` pointing to the folder containing the `sub-*` directories. Step 4A can verify their records without a root `dataset_description.json`. If the description is present, it must contain `Name` and `BIDSVersion`.

A [Step 6 reprocessing study](../../../🔴06-archive-merge/docs/06_00_archive.md#reprocess-from-participant-zips) may include a portable verification record. For older datasets without saved selection evidence, Step 4A checks the Step 1 receipt and the recorded original conversion files. The default receipt is `Step01_selection/2.selected-data/07.run-manifest.json`. Use `--selection` when the receipt is stored elsewhere.

### External datasets without participant mappings

Provide the [selection receipt](../../../🔴01-selection/docs/01_00_select_scans.md#keep-the-selection-reproducible) and independent conversion hashes.

```sh
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py" "$ADNI_WORK_DIR" \
  --bids "/path/to/bids" --evidence "/path/to/conversion-hashes.csv"
```

The CSV needs `SOURCE_PTID`, `STUDY_DATE`, `MODALITY`, `SOURCE_IMAGE_ID` and `NIFTI_SHA256`. Keep it outside BIDS. Use `--selection` for a receipt stored elsewhere.

External datasets need complete sidecars for verification.

## Locate the binding

Step 4A prints the binding folder. The [Step 4A Run command](../README.md#run) uses `Step04A_preparation/binding/` by default. Legacy studies may use `02-bids/binding/`. A new dataset gets `binding-2/`, `binding-3/` and so on. Use `--binding-dir` to choose a fresh folder for revised settings.

The receipt records which scripts produced the plans. Later commands verify the recorded inputs, outputs and shared validation modules without opening the Step 4A scripts.

When the shared validation code has changed since binding, run Step 4A with `--binding-dir` and a fresh folder. Use the new receipt with `--binding` in Step 4B.

## Read the decision

In the folder printed by Step 4A, check `PREPROCESSING_READY` and `READINESS_BLOCKERS` in `04.epi-execution-manifest.csv`. For `exact_pair_BIDS_identity_pending`, find the Image ID and `REASON` in `03.file-audit.csv`.

- Match acquisition dates, Image IDs, series UIDs, source grades and NIfTI hashes.
- Check manufacturer and field strength in both JSON files. Compare scanner models when available.
- Check BOLD repetition time, `SliceTiming` and the slice axis (`SliceEncodingDirection` or the NIfTI header). Review the [phase-encoding evidence](03_00_prepare.md#restore-a-missing-phase-encoding-direction) and [Philips timing](02_05_restore_philips_slice_timing.md) for unresolved metadata.

Only ready pairs enter `05.execution-plans.json`. If none qualify, Step 4A stops before imaging.

[ADNI reference selection](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=434) · [BIDS specification paper](https://doi.org/10.1038/sdata.2016.44) · [Verification evidence](../../../support/docs/00_09_stage_evidence.md#stage-5-d)
