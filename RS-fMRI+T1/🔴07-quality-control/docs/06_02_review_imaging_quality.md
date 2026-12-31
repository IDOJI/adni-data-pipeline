# Review motion and anatomical quality

After [preprocessing](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_04_process_sessionwise.md), check FD and DVARS in fMRIPrep confounds and both hemispheres’ Euler values in FreeSurfer logs.

## Motion

Use the [manual paths](../../🔴00-installation/docs/00_02_manual_setup.md#paths-for-a-manual-run) and the fMRIPrep root containing `sub-*/ses-*/func/`.

```sh
python 🔴07-quality-control/code/optional/imaging/06_02_summarize_motion_from_confounds.py \
  --derivatives-dir "$CASE/derivatives/fmriprep" --output-dir "$RESULTS/qc/motion"
```

## Euler values

Run from the QC directory to keep temporary FreeSurfer files there.

```sh
(
  cd "$RESULTS/qc/motion" &&
  python "$RSFMRI_ROOT/🔴07-quality-control/code/optional/imaging/06_03_extract_euler_from_freesurfer.py" \
    --freesurfer-dir "$CASE/derivatives/fmriprep/sourcedata/freesurfer" \
    --output-tsv "$RESULTS/qc/motion/euler_summary.tsv"
)
```

## Review the QC results

- Check `motion_summary.tsv` and `motion_timeseries.tsv` against the session. Only the first undefined FD counts as zero. Later missing or nonfinite values, negative FD or an empty series stop the summary. [Retained duration](06_01_check_retained_duration.md)
- Check missing values in `euler_summary.tsv`. Default · ten distinct participants per site. Standalone `--euler-min-reference-subjects` accepts three or more.
- [XCP-D QC](../../🔴05-postprocessing-XCP-D/docs/04_01_denoise_and_check_results.md) combines the metrics with MRIQC and visual review. For small sites, complete the [cohort review fields](06_00_review_cohort.md#review-options).

## Standalone decisions

[06_04_finalize_inclusion.py](../code/optional/imaging/06_04_finalize_inclusion.py) reads CSV or TSV MRIQC flags and writes `included_sessions.tsv`, `excluded_sessions.tsv` and `pending_review.tsv`. Missing matches or incomplete metrics stay pending. Missing explicit files raise errors. Complete source and clinical checks separately.

## Sources

[Power et al. (2012)](https://doi.org/10.1016/j.neuroimage.2011.10.018) · [Rosen et al. (2018)](https://doi.org/10.1016/j.neuroimage.2017.12.059) · [evidence record](../../support/docs/00_09_stage_evidence.md#stage-8)
