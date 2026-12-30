# Sessionwise fMRIPrep for one pair

## Run fMRIPrep

After [MRIQC and intake](03_02_measure_image_quality.md), use the same `$CFG` to preview the command. The runner mounts the verified pair read-only at `/data` and writes derivatives to `/out`.

```sh
python 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/bids_identity/_02_22_prepare_seeded_pair.py dry-run --stage fmriprep --config "$CFG"
```

Confirm the subject, session and [options](#what-the-fmriprep-options-do). Launch once per attempt. For iteration traces, use the [ANTs logging launcher](03_05_log_ants_iterations.md) in place of the next command.

```sh
python 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/bids_identity/_02_22_prepare_seeded_pair.py run --stage fmriprep --config "$CFG"
```

Check the native HTML report, `*_desc-preproc_bold.nii.gz` and `*_desc-confounds_timeseries.tsv` in `$CASE/derivatives/fmriprep/`. The latest fMRIPrep attempt under `$CASE/logs/` records the Docker command, source, exit code and input checks in `run.json`. Look for `execution_completed_QC_required`, `exit_code: 0` and `input_unchanged: true`. Then inspect [motion and Euler values](../../../🔴07-quality-control/docs/06_02_review_imaging_quality.md) and [retained duration](../../../🔴07-quality-control/docs/06_01_check_retained_duration.md).

<a id="what-the-fmriprep-options-do"></a>

## fMRIPrep options

| Preview option | What it does to this session |
|---|---|
| `--participant-label`, `--task-id rest`, `--bids-filter-file /config/filter.json` | Select the participant and resting BOLD. The generated filter selects BOLD and T1w from the [verified pair’s execution session](03_00_preprocess.md#processing-order). |
| `--subject-anatomical-reference sessionwise` | Align the visit’s BOLD to its own T1w reference. |
| `--ignore fieldmaps` | Ignore field maps for every session. |
| `--force syn-sdc`, `--use-syn-sdc error` | Require anatomy-based SyN when [EPI correction](03_00_preprocess.md#epi-correction) is on and the BOLD JSON supplies a valid phase-encoding direction. If SyN was requested and fails, the session fails. |
| `--output-spaces MNI152NLin6Asym:res-2 MNI152NLin2009cAsym fsnative fsaverage:den-10k func` | Write the 2 mm MNI152NLin6Asym grid for Step 5 plus a second MNI template, individual and standard cortical surfaces, and native functional space. |
| `--fs-license-file /license.txt`, `--fs-subjects-dir /fsdir` | Supply the license and preserve FreeSurfer reconstructions for surface sampling and the Step 7 Euler check. |
| `--cifti-output 91k` | Sample BOLD at about 91,000 cortical and subcortical locations in a CIFTI dense time series (`*.dtseries.nii`). |
| `--random-seed 1123`, `--skull-strip-fixed-seed` | Fix the run seed and brain extraction initialization. Check the extracted boundary on the T1w report. |

Inspect motion estimates and corrected BOLD-to-T1w alignment in the report. Slice-timing correction requires usable `SliceTiming` acquisition times. `PhaseEncodingDirection` supplies the axis and sign for distortion correction. [fMRIPrep 25.2.7 processing details](https://fmriprep.org/en/25.2.7/workflows.html) · [Option reference](https://fmriprep.org/en/25.2.7/usage.html)

The private pair YAML supplies `runs`, `output_spaces` and `resources`. The [command builder](../code/sessionwise_preprocessing/_03_04_run_session.py) sets the field-map policy and CIFTI request. The [seed policy](../../../support/workflow/_seed_policy.py) adds the skull-stripping flag. The manual template uses `--nprocs 2 --omp-nthreads 1 --mem-mb 4000`. See [Docker and execution controls, including `-w`, `--notrack` and `--stop-on-first-crash`](../../../🔴00-installation/docs/00_02_manual_setup.md#read-a-docker-preview).

## Publish the completed pair

Run the [publisher](../code/sessionwise_preprocessing/_03_06_publish_pairs.py) only for a manually verified pair after both tools succeed. `$RESULTS` must contain `pair/verified-config.yaml`. The standard study runner and [managed batch](03_09_run_local_batch.md) publish their own pairs.

```sh
python 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/_03_06_publish_pairs.py --root "$RESULTS"
```

The publisher checks both runs and their inputs. It writes `pair_metadata.json` and both derivative trees under `results/<PTID>/<pair>/` using the [verified archive label](03_00_preprocess.md#pair-archives). It uses clone copies on macOS and regular copies on Linux and WSL 2. Use a filesystem supporting symbolic links and keep `runs/`, work folders and logs for [manual postprocessing](../../../🔴05-postprocessing-XCP-D/docs/04_01_denoise_and_check_results.md).

## Standalone configuration

If you already maintain a standalone seeded YAML, set `source_bids`, `source_manifest`, `source_phase_evidence`, `freesurfer_license` and a fresh `runtime` in your private copy. `runs` must match the actual subject/session, PTID, EPI image ID and study phase. Supply `images`, `output_spaces` and the [seeded resource settings](03_01_fixed_seed_settings.md). The input manifest and phase-evidence files must match the source. Run preparation and intake once.

```sh
export STANDALONE_CFG="$DATA/config/preprocessing-seeded.yaml"
python 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/_03_03_run_seeded_session.py --config "$STANDALONE_CFG" prepare &&
python 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/_03_03_run_seeded_session.py --config "$STANDALONE_CFG" intake
```

For the [standalone runner](../code/sessionwise_preprocessing/_03_03_run_seeded_session.py), `--subject` takes the bare `runs[].subject` label. The example below reads it from a single-case YAML. Review the intake decision before executing these commands. Run the second stage once MRIQC succeeds.

```sh
SUB=$(python -c 'import sys,yaml; case, = yaml.safe_load(open(sys.argv[1]))["runs"]; print(case["subject"])' "$STANDALONE_CFG") &&
python 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/_03_03_run_seeded_session.py --config "$STANDALONE_CFG" \
  run --stage mriqc --subject "$SUB"
```

```sh
python 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/_03_03_run_seeded_session.py --config "$STANDALONE_CFG" \
  run --stage fmriprep --subject "$SUB"
```

The manual publisher requires the verified pair layout and binding evidence.

[Esteban et al. (2019)](https://doi.org/10.1038/s41592-018-0235-4) · [ADNI guidance on EPI–T1 pairing](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=434) · [Evidence and project policy](../../../support/docs/00_09_stage_evidence.md#stage-7-b)
