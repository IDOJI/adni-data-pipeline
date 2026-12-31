# Archived workflow material

Everything under `legacy/` is retained for historical reference and is pending retirement. Do not use it to run the current study pipeline. Start with [Step 0](../🔴00-installation/README.md) and follow the current numbered stage READMEs.

## Clinica conversion records

- [`clinica/docs/02_06_review_clinica_conversion.md`](clinica/docs/02_06_review_clinica_conversion.md) records the former converted-image QC method and its source context.
- [`clinica/docs/02_09_review_historical_clinica.md`](clinica/docs/02_09_review_historical_clinica.md) indexes the archived review material.
- `clinica/original/` preserves the former environment description, fingerprint adapter and cluster scripts. The archived shell scripts now refer to the renamed configuration helper. The original scientific workflow is retired.
- `clinica/code/`, `clinica/tests/` and `clinica/diagrams/` retain derived code, the old mastersheet-based sample counter, checks and diagrams.

The current workflow converts selected DICOM series in [Step 2](../🔴02-dicom-to-nifti/README.md) and builds BIDS in [Step 3](../🔴03-bids/README.md). [Step 4A](../🔴04-preprocessing-fMRIPrep/a-preparation/README.md) checks the selected pairs.

## Archived volume-only fMRIPrep and XCP-D pilot

[`volume_workflow/`](volume_workflow/README.md) preserves a former aCompCor pilot, its methods/evidence notes and standalone helpers. It is historical material and does not define the current Step 4B or Step 5 workflow.

## Earlier selection reconciliation

[`selection/code/_01_08_reconcile.py`](selection/code/_01_08_reconcile.py) is a retired comparison utility. It is not an input or selection authority for the current Step 1 workflow. Use the current [scan selection stage](../🔴01-selection/README.md).

## Retired checkout migration

The [migration utility](migration/docs/00_15_repository_independence.md), [service handoff](migration/docs/00_16_live_service_handoff.md) and [retirement record](migration/docs/00_17_repository_cleanup.md) describe the previous standalone checkout. New studies use the source files in this repository.

## Historical date-based sessions

[Date-based conversion](migration/code/convert_date_sessions.py) preserves the old NIfTI import for comparison. It does not update the active study. Step 3 requires the Image ID mapping from Step 1.

### Preview Philips slice timing for older sessions

For a working copy with date-labelled sessions, preview the changes and inspect the TSV before applying them. Check the participant, acquisition date, UID and slice order against the original acquisition. To apply the reviewed changes, run the same command without `--dry-run`.

```sh
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/a-preparation/code/internal/metadata/_02_04_insert_philips_slicetiming.py" --dry-run \
  --bids-dir "$ADNI_WORK_DIR/02-bids/rawdata" \
  --metadata-csv "$ADNI_WORK_DIR/LONI_download/clindata/NFQ.csv" \
  --report-tsv "$ADNI_WORK_DIR/review/philips-slice-timing.tsv"
```
