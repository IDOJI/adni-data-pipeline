# Retained frames and run identity

For [optional atlas extraction](04_06_extract_regional_timeseries.md), map censored frames to their original acquisition times and verify the source Image ID against the [inclusion audit](../../🔴07-quality-control/docs/06_05_audit_eligibility.md).

## Select one run

Work from `RS-fMRI+T1/`. Replace the synthetic paths and IDs below. Use matching subject, session, task and run entities across BIDS, fMRIPrep and XCP-D. Keep any run or acquisition suffix in `stem`. Use the exact template space in the derivatives.

```sh
mapper=🔴05-postprocessing-XCP-D/code/optional/atlas_bold/04_09_atlas_inputs.py
stem=sub-ADNI999S9999_ses-M000_task-rest
func=sub-ADNI999S9999/ses-M000/func
raw="/DATA/bids/$func/$stem"
pre="/DATA/fmriprep/$func/${stem}_space-MNI152NLin6Asym_desc-preproc_bold"
denoised="/DATA/xcp_d/$func/${stem}_space-MNI152NLin6Asym_desc-denoised_bold"
outliers="/DATA/xcp_d/$func/${stem}_outliers.tsv"
inclusion="/DATA/Step07_quality-control/inclusion"
image_id=999999999
audit="/DATA/audit/run-001"
```

For a standard study, use the verified pair’s Step 4B subject output at `Step04B_preprocessing-fMRIPrep/<PTID>/sessions/<pair>/fmriprep/`, with matching session labels. Read the successful Step 5 run output from `Step05_postprocessing-XCP-D/<PTID>/sessions/<pair>/runs/<run-key>/xcp_d/`. Use `$ADNI_WORK_DIR/Step07_quality-control/inclusion` for the audit. Choose a new output directory for each run.

## Map censored frames

Set `--dummy-volumes` to the actual `n_removed_dummy_volumes` in [output validation](04_01_denoise_and_check_results.md#verify). This example assumes zero. The mapper verifies the outlier rows, binary censor flags, repetition time and retained volume count.

```sh
python "$mapper" frames \
  --raw-bold "${raw}_bold.nii.gz" --raw-json "${raw}_bold.json" \
  --bold "$denoised.nii.gz" --bold-json "$denoised.json" \
  --outliers "$outliers" --dummy-volumes 0 --output-dir "$audit/acquisition-map"
```

Check `acquisition_frames.tsv` and `artifact.json`. The table maps each retained frame to its zero-based raw index and nominal acquisition time in seconds.

## Link the Image ID

Use the source EPI Image ID from the audit. The mapper checks the series UID, date, participant, BIDS entities and declared `Sources` chain from raw BOLD through fMRIPrep to XCP-D. Stop if any link is ambiguous.

```sh
python "$mapper" link-run \
  --raw-bold "${raw}_bold.nii.gz" --raw-json "${raw}_bold.json" \
  --bold "$denoised.nii.gz" --bold-json "$denoised.json" \
  --preprocessed-json "$pre.json" --inclusion "$inclusion" --image-id "$image_id" \
  --output-dir "$audit/bids-link"
```

Check `linked_run.tsv` and `artifact.json`. Pass the two **directories** to extraction with `--frame-map` and `--run-link`. The run link retains the audit’s eligibility status.
