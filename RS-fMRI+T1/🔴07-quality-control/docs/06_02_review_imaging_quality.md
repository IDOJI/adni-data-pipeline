# Review motion and anatomical quality

The motion script reads framewise displacement (FD) and DVARS from fMRIPrep confounds. The Euler script reads left and right hemisphere values from FreeSurfer reconstruction logs. Run these after [preprocessing](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_04_process_sessionwise.md) succeeds.

## Motion

`--derivatives-dir` is the fMRIPrep dataset root containing `sub-*/ses-*/func/`. `--output-dir` receives the summary and per-frame table. The paths below follow the [manual run layout](../../🔴00-installation/docs/00_02_manual_setup.md#paths-for-a-manual-run).

```sh
python 🔴07-quality-control/code/_06_02_summarize_motion_from_confounds.py \
  --derivatives-dir "$CASE/derivatives/fmriprep" --output-dir "$RESULTS/qc/motion"
```

## Euler values

`--freesurfer-dir` is the parent of the reconstructed subjects. `--output-tsv` is a file. Run from the QC directory so temporary files from the optional FreeSurfer fallback stay there.

```sh
(
  cd "$RESULTS/qc/motion" &&
  python "$RSFMRI_ROOT/🔴07-quality-control/code/_06_03_extract_euler_from_freesurfer.py" \
    --freesurfer-dir "$CASE/derivatives/fmriprep/sourcedata/freesurfer" \
    --output-tsv "$RESULTS/qc/motion/euler_summary.tsv"
)
```

## Review the QC results

- Compare `motion_summary.tsv` and `motion_timeseries.tsv` with the expected session. Only the first undefined FD counts as zero. Later missing or nonfinite values, negative FD and an empty series stop the summary. [Check retained duration](06_01_check_retained_duration.md)
- Review missing values in `euler_summary.tsv`. The session-specific default requires ten distinct reference participants per site. For the standalone check, `--euler-min-reference-subjects` accepts at least three.
- [XCP-D QC](../../🔴05-postprocessing-XCP-D/docs/04_01_denoise_and_check_results.md) combines the metrics with MRIQC and visual review. For small sites, complete the [cohort review fields](06_00_review_cohort.md#review-options).

## Standalone decisions

`_06_04_finalize_inclusion.py` accepts CSV or TSV MRIQC flags and writes `included_sessions.tsv`, `excluded_sessions.tsv` and `pending_review.tsv`. Missing matches and incomplete metrics remain pending. An explicitly supplied missing file raises an error. Source and clinical checks still apply.

## Sources

[Power et al. (2012)](https://doi.org/10.1016/j.neuroimage.2011.10.018) · [Rosen et al. (2018)](https://doi.org/10.1016/j.neuroimage.2017.12.059) · [evidence record](../../support/docs/00_09_stage_evidence.md#stage-8)
