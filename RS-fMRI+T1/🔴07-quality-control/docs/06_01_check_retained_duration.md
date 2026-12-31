# Check retained low-motion duration

Standalone criteria · at most 30% of frames above 0.5 mm FD and at least 300 seconds retained. Initial non-steady-state frames count separately.

## Compute the frame mask

Use raw BIDS and fMRIPrep from the **same session**. Set `CASE` and `RESULTS` with the [manual paths](../../🔴00-installation/docs/00_02_manual_setup.md#paths-for-a-manual-run). Choose a new output directory.

```sh
python 🔴07-quality-control/code/optional/imaging/06_01_motion_duration.py \
  --bids-root "$CASE/bids" --derivatives-root "$CASE/derivatives/fmriprep" \
  --output-dir "$RESULTS/qc/retained-duration"
```

## Check the result

Check frame count and TR against the original BOLD. Keep `paper_motion_summary.tsv`, masks and `paper_motion_provenance.json`. XCP-D uses separate thresholds.

## Sources

[Power et al. (2012)](https://doi.org/10.1016/j.neuroimage.2011.10.018) · [Rutherford et al. (2026)](https://doi.org/10.21203/rs.3.rs-11132707/v1) · [evidence record](../../support/docs/00_09_stage_evidence.md#stage-8-a)
