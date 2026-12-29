# Volume-only fMRIPrep and XCP-D

Use this profile for a BIDS session with T1w and resting BOLD. fMRIPrep produces MNI152NLin2009cAsym 2 mm volumes and confounds and skips FreeSurfer reconstruction. XCP-D uses aCompCor without global signal regression, FD 0.5 mm and a 240-second minimum.

## Configure your session

Set [your input and results paths](../../../🔴00-installation/docs/00_02_manual_setup.md#paths-for-a-manual-run). The example expects `$DATA/bids/dataset_description.json`, one `sub-*/ses-*/` folder with `func/*_task-rest*_bold.nii.gz` and its BIDS metadata, and a T1w under the session or subject `anat/` folder. Verify acquisition metadata for SyN correction.

| Field in the [seeded example](../code/volume_workflow/config.seeded.example.json) | What to set in your private copy |
|---|---|
| `paths.bids` | Root containing `dataset_description.json` |
| `fs_license`, `paths.templateflow` | Your FreeSurfer license and a writable copy of the template cache |
| `paths.fmriprep_output`, `paths.xcpd_output` | Separate derivative directories |
| `paths.fmriprep_work`, `paths.xcpd_work`, `paths.logs` | Separate work caches and run logs under your results folder |
| `runs` | Selected BIDS labels without `sub-` and `ses-` |

The setup selects a single session automatically. For several sessions, first run `export BIDS_SESSION="sub-label/ses-label"` with the intended relative folder. Use a new `$RESULTS` directory. The script copies the cache and creates `volume.json` once, preserving the seed, images, output space and denoising settings.

```sh
python - <<'PY'
import json, os, shutil
from pathlib import Path
data, out = Path(os.environ["DATA"]), Path(os.environ["RESULTS"])
bids = data / "bids"
sessions = sorted(p for p in bids.glob("sub-*/ses-*") if p.is_dir())
if os.environ.get("BIDS_SESSION"):
    sessions = [p for p in sessions if str(p.relative_to(bids)) == os.environ["BIDS_SESSION"]]
if len(sessions) != 1:
    raise SystemExit("Export BIDS_SESSION with one existing sub-label/ses-label and retry.")
session, = sessions
cfg = json.loads(Path("🔴04-preprocessing/b-preprocessing/code/volume_workflow/config.seeded.example.json").read_text())
cfg["runs"] = [{"subject": session.parent.name[4:], "session": session.name[4:]}]
cfg["paths"] = {k: str(out/k) for k in cfg["paths"]}
cfg["paths"]["bids"] = str(bids)
cfg["fs_license"] = str(data/"license.txt")
cache = (data/"templateflow").resolve()
if (out/"templateflow").resolve().is_relative_to(cache):
    raise SystemExit("Choose a results directory outside the input TemplateFlow cache.")
shutil.copytree(cache, out/"templateflow")
with (out/"volume.json").open("x") as f:
    json.dump(cfg, f, indent=2)
PY
```

## Run fMRIPrep

Preview the [volume runner](../code/volume_workflow/03_20_seeded_volume_workflow.py) in each new terminal to restore the labels. Resolve any `ERROR` before running a container.

```sh
export VOL="$RESULTS/volume.json"
SUB=$(python -c 'import json,sys; run, = json.load(open(sys.argv[1]))["runs"]; print(run["subject"])' "$VOL") &&
SES=$(python -c 'import json,sys; run, = json.load(open(sys.argv[1]))["runs"]; print(run["session"])' "$VOL") &&
python 🔴04-preprocessing/b-preprocessing/code/volume_workflow/03_20_seeded_volume_workflow.py --config "$VOL" dry-run \
  --stage fmriprep --subject "$SUB" --session "$SES"
```

Check the participant and session in `argv`. The [command builder](../code/volume_workflow/_03_21_volume_workflow.py) supplies these fMRIPrep 25.2.7 options after the image name.

<a id="what-the-volume-fmriprep-options-do"></a>

### fMRIPrep options

| Option in the preview | What happens to the data |
|---|---|
| `/input /output participant`, `--participant-label`, `--session-label`, `--task-id rest` | Select the participant, visit and resting series for `fmriprep_output/`. |
| `--subject-anatomical-reference sessionwise` | Align BOLD to the visit’s own T1w reference. |
| `--use-syn-sdc error` | Request SyN for field-map-free inputs. Missing required information stops processing. With field maps, check the method in the report. |
| `--output-spaces MNI152NLin2009cAsym:res-2` | Resample BOLD on the template’s 2 mm grid. |
| `--fs-no-reconall`, `--fs-license-file /license.txt` | Skip surface reconstruction while supplying the FreeSurfer license. |
| `--return-all-components` | Save all CompCor components for subsequent selection by XCP-D. |
| `--random-seed 1123`, `--skull-strip-fixed-seed` | Fix initialization for brain extraction. Inspect the T1w mask overlay. |
| `--output-layout bids`, `-w /work` | Keep BIDS derivatives separate from intermediate work files. |

Check motion, alignment and slice-timing correction in the HTML report. Correction requires usable `SliceTiming` metadata. Keep the confounds TSV for denoising. [fMRIPrep workflow](https://fmriprep.org/en/25.2.7/workflows.html) · [fMRIPrep options](https://fmriprep.org/en/25.2.7/usage.html)

### Run and verify preprocessing

```sh
python 🔴04-preprocessing/b-preprocessing/code/volume_workflow/03_20_seeded_volume_workflow.py --config "$VOL" run \
  --stage fmriprep --subject "$SUB" --session "$SES" &&
python 🔴04-preprocessing/b-preprocessing/code/volume_workflow/03_20_seeded_volume_workflow.py --config "$VOL" verify \
  --stage fmriprep --subject "$SUB" --session "$SES"
```

Continue when `verify` prints `structural_checks_passed_visual_and_scientific_qc_required`. Inspect the HTML report, preprocessed BOLD and confounds under `$RESULTS/fmriprep_output/`.

## Run XCP-D

Preview only after verification. XCP-D reads the selected session’s fMRIPrep outputs even during a dry run.

```sh
python 🔴04-preprocessing/b-preprocessing/code/volume_workflow/03_20_seeded_volume_workflow.py --config "$VOL" dry-run \
  --stage xcpd --subject "$SUB" --session "$SES"
```

<a id="what-the-volume-xcp-d-options-do"></a>

### XCP-D options

| XCP-D 26.2.0 option | What happens to the time series or outputs |
|---|---|
| `--mode linc`, `--input-type fmriprep`, `--file-format nifti` | Apply the LINC preset with explicit overrides. Confirm `--participant-label`, `--session-id` and `--task-id rest` match the preview. |
| `--dummy-scans auto` | Remove initial non-steady-state volumes flagged by fMRIPrep. |
| `--nuisance-regressors acompcor` | Check the design TSV for five white-matter and five cerebrospinal-fluid components, motion parameters and derivatives, cosine drift terms and no global signal regressor. |
| `--despike n`, `--motion-filter-type none`, `--head-radius 50` | Skip despiking. Compute framewise displacement (FD) between volumes from unfiltered motion, converting rotations with a 50 mm radius. |
| `--fd-thresh 0.5`, `--censor-between 0`, `--output-type censored` | Remove frames with FD above 0.5 mm and keep short eligible stretches. Check the outlier TSV for removed frames. |
| `--min-time 240` | Require 240 seconds after dummy removal and motion censoring (120 retained frames at TR 2 s). |
| `--lower-bpf 0.01`, `--upper-bpf 0.08`, `--bpf-order 2` | Apply a 0.01–0.08 Hz Butterworth temporal filter with order parameter 2. |
| `--smoothing 6` | Keep unsmoothed data and write a second denoised series smoothed at 6 mm full width at half maximum. |
| `--combine-runs n`, `--warp-surfaces-native2std n`, `--skip alff reho parcellation` | Keep separate voxel time series. Omit surface warping, amplitude and synchrony maps, atlas signals and connectivity. |
| `--linc-qc y`, `--abcc-qc n`, `--output-layout bids` | Write LINC metrics and BIDS derivatives. Skip the ABCC motion and summary reports. |

In `volume.json`, the `postprocessing` fields `fd_threshold_mm`, `minimum_retained_seconds`, `high_pass_hz`, `low_pass_hz` and `smoothing_fwhm_mm` set the corresponding values above. The separate output audit checks the 30% censoring limit. The runner sets the aCompCor model in code. [XCP-D processing details](https://xcp-d.readthedocs.io/en/26.2.0/workflows.html) · [XCP-D options](https://xcp-d.readthedocs.io/en/26.2.0/usage.html)

Both programs use 8 Docker CPUs and 24 GiB. `--nprocs 8 --omp-nthreads 1 --mem-mb 20000` sets the application budgets. Shared options include `--random-seed 1123`, `--fs-license-file`, a stage-specific `-w /work`, `--notrack` and `--stop-on-first-crash`. The output mount switches to `xcpd_output/` for XCP-D. [How to read Docker and runtime options](../../../🔴00-installation/docs/00_02_manual_setup.md#read-a-docker-preview)

### Run and verify denoising

```sh
python 🔴04-preprocessing/b-preprocessing/code/volume_workflow/03_20_seeded_volume_workflow.py --config "$VOL" run \
  --stage xcpd --subject "$SUB" --session "$SES" &&
python 🔴04-preprocessing/b-preprocessing/code/volume_workflow/03_20_seeded_volume_workflow.py --config "$VOL" verify \
  --stage xcpd --subject "$SUB" --session "$SES"
```

Look for the same successful verification status, then review the denoised BOLD and report under `$RESULTS/xcpd_output/`. Attempt records and command lines are in `$RESULTS/logs/`. The [output audit](../code/volume_workflow/_03_23_audit_outputs.py) requires a staged archive with `bids/`, `derivatives/` and `logs/staging_manifest.json`. Check its `--help` before using it.

## Check missing NIfTI units

New XCP-D runs check smoothed headers automatically. For an older completed run with missing units, first check [the correction criteria](03_07_volume_profile_methods.md#nifti-metadata-verification). The latest attempt must have succeeded with unchanged inputs and the same output directory. Run the following only for that session.

```sh
python 🔴04-preprocessing/b-preprocessing/code/volume_workflow/03_20_seeded_volume_workflow.py --config "$VOL" finalize-xcpd \
  --stage xcpd --subject "$SUB" --session "$SES"
```

Inspect `logs/metadata_finalizations/` for the original run record and `finalization.json`. Confirm the review status and recheck the image.

[Behzadi et al. (2007)](https://doi.org/10.1016/j.neuroimage.2007.04.042) · [Esteban et al. (2019)](https://doi.org/10.1038/s41592-018-0235-4) · [Mehta et al. (2024)](https://doi.org/10.1162/imag_a_00257) · [Evidence and project policy](../../../support/docs/00_09_stage_evidence.md#stage-7-a)
