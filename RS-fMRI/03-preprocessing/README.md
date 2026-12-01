# 03 · fMRIPrep preprocessing

MRIQC checks each verified BOLD–T1w pair from stage 02, and fMRIPrep writes preprocessed images, confounds and an HTML report to `$STUDY/03-imaging/results/<PTID>/<pair>/fmriprep/`.

```sh
python 03-preprocessing/03_00_preprocess.py "$STUDY" --bids "$STUDY/02-bids/rawdata"
```

[Input paths and processing order](03_00_preprocess.md)

<details>
<summary>Guides and scripts</summary>

| Order | Guide |
|---|---|
| 03.00 | [Run MRIQC and fMRIPrep](03_00_preprocess.md) |
| 03.01 | [Fixed seeds and thread settings](03_01_fixed_seed_settings.md) |
| 03.02 | [Measure T1w and BOLD quality with MRIQC](03_02_measure_image_quality.md) |
| 03.03 | [Choose a fMRIPrep processing profile](03_03_choose_fmriprep_profile.md) |
| 03.04 | [Preprocess and publish a verified scan pair](sessionwise_preprocessing/03_04_process_sessionwise.md) |
| 03.05 | [Record ANTs registration iterations](03_05_log_ants_iterations.md) |
| 03.06 | [Run the alternative volume-based profile](volume_workflow/03_06_run_volume_profile.md) |
| 03.07 | [Methods for the volume-based profile](volume_workflow/03_07_volume_profile_methods.md) |
| 03.08 | [Literature behind the volume-based profile](volume_workflow/03_08_volume_profile_evidence.md) |
| 03.09 | [Run a managed local imaging batch](03_09_run_local_batch.md) |
| 03.10 | [Summarize recorded processing times](03_10_summarize_processing_times.md) |
| 03.11 | [Monitor and reconcile elapsed processing times](03_11_track_processing_times.md) |
| 03.12 | [Script reference](03_12_script_reference.md) |

</details>
