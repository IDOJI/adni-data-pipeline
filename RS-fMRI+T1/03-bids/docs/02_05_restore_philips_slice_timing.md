# Restore Philips slice timing

## Convert with the Step 1 NFQ table

For a Philips BOLD scan missing `SliceTiming`, check the source slice axis and acquisition order. Use a fresh BIDS destination and the exact NFQ file from Step 1.

```sh
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" convert \
  --bids "$ADNI_WORK_DIR/bids-reviewed" \
  --philips-nfq "$ADNI_WORK_DIR/LONI_download/clindata/NFQ.csv"
```

The converter checks the NFQ hash and requires a unique match on participant, series UID, date and available series number. It checks repetition time, slice count, axis and timing range. An unresolved match stops conversion.

## Verify the repair

Review the matched row and both JSON hashes in `sourcedata/conversion/conversion.json` under the new BIDS folder. Binding replays the repair against the same NFQ table. Run only the [`bind` command](02_00_prepare_bids.md#choose-a-revised-bids-destination) to verify the new dataset.

[ADNI NFQ and slice order](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=1822) · [Sladky et al. (2011)](https://doi.org/10.1016/j.neuroimage.2011.06.078) · [Rutherford et al. (2026), preprint](https://doi.org/10.21203/rs.3.rs-11132707/v1) · [Timing evidence](../../support/docs/00_09_stage_evidence.md#stage-4-b)
