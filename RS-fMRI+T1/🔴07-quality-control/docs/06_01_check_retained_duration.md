# Check retained low-motion duration

This standalone check reports whether at most 30% of frames exceed 0.5 mm framewise displacement (FD) and at least 300 seconds remain. It reports initial non-steady-state frames separately.

## Compute the frame mask

Use the two inputs from the **same session**. `--bids-root` is the raw BIDS copy, `--derivatives-root` is the fMRIPrep output and `--output-dir` is a new QC directory. The [manual path setup](../../🔴00-installation/docs/00_02_manual_setup.md#paths-for-a-manual-run) supplies `CASE` and `RESULTS`.

```sh
python 🔴07-quality-control/code/06_01_motion_duration.py \
  --bids-root "$CASE/bids" --derivatives-root "$CASE/derivatives/fmriprep" \
  --output-dir "$RESULTS/qc/retained-duration"
```

## Check the result

Match the frame count and repetition time to the original BOLD scan. Keep `paper_motion_summary.tsv`, the frame masks and `paper_motion_provenance.json` with the time series. The script leaves images unchanged. XCP-D applies its own FD and duration thresholds.

## Sources

[Power et al. (2012)](https://doi.org/10.1016/j.neuroimage.2011.10.018) · [Rutherford et al. (2026)](https://doi.org/10.21203/rs.3.rs-11132707/v1) · [evidence record](../../support/docs/00_09_stage_evidence.md#stage-8-a)
