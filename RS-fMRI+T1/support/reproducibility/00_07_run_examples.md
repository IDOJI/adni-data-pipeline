# Runnable examples

Run from `RS-fMRI+T1/` with the [Python environment](../../🔴00-installation/README.md#run) activated. Use a new external directory for each run.

| Goal | Example | Requirements after Python setup |
|---|---|---|
| See why a BOLD scan was paired or held | [Image ID pairing](#offline-image-id-pairing-example) | Offline |
| Check QC, clinical and export code | [Synthetic analysis](#offline-synthetic-example) | Offline |
| Process public images | [OpenNeuro](#real-public-image-example) | Docker, container downloads and a FreeSurfer license |

## Offline Image ID pairing example

Start here to follow one synthetic participant from the [Step 1 selection](../../🔴01-selection/README.md) to [Step 3 BIDS conversion](../../🔴03-bids/README.md) and [Step 4A pair verification](../../🔴04-preprocessing-fMRIPrep/a-preparation/README.md). The example creates the collection and QC tables and four selected tiny NIfTI/JSON pairs. The held I202 appears only in the selection tables. It skips DICOM conversion and stops before preprocessing. Step 3 copies the selected files from `Step02_dicom-to-nifti/` into the sibling `Step03_BIDS/`. It reads the original JSON directly from Step 2 and writes an independent NIfTI copy and a new BIDS sidecar for each session.

```sh
export PAIR_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/adni-pairing.XXXXXX")/study"
python support/reproducibility/00_24_run_pairing_example.py --root "$PAIR_ROOT"
```

Expect `PASS` in `$PAIR_ROOT/verification.json`. All three BOLD scans share a visit label. The acquisition dates explain the two verified sessions and the hold.

| BOLD Image ID | Acquisition | T1w choice | What to check under `$PAIR_ROOT` |
|---|---|---|---|
| I200 | January 1 | I100 on January 1 | `metadata/bids_session_mapping.tsv` shows an interval of 0 days. |
| I201 | January 9 | I101 on January 11 | `Step03_BIDS/sub-999S9999/ses-EPII201T1I101/` contains independent copies of both images. The positive interval means the T1w came two days later. |
| I202 | January 6 | Both T1w scans are five days away | `Step01_selection/images/05.pairing-review.csv` lists the tie. No BIDS session is created for I202. |

The BIDS dataset is rooted directly at `Step03_BIDS/`. `Step03_BIDS/sub-<id>/sub-<id>_mapping.json` records each participant’s source-to-copy paths, and the original JSON files remain in `Step02_dicom-to-nifti/`. The binding receipt is `Step04A_preparation/binding/07.binding-receipt.json`. Its two execution plans passed identity checks. Neither pair has undergone imaging or clinical review. To recheck the saved evidence without writing files, run

```sh
python support/reproducibility/00_24_run_pairing_example.py --root "$PAIR_ROOT" --verify-only
```

## Offline synthetic example

Exercises the actual QC, clinical, ROI-extraction and scalar-export code with synthetic inputs. It does not run MRIQC/fMRIPrep/XCP-D imaging.

```sh
export TOY_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/adni-toy.XXXXXX")/run"
python support/reproducibility/_00_21_run_synthetic_example.py init --root "$TOY_ROOT"
python support/reproducibility/_00_21_run_synthetic_example.py run --root "$TOY_ROOT" --step all
python support/reproducibility/_00_21_run_synthetic_example.py verify --root "$TOY_ROOT"
```

Expected result: `PASS` in `verification.json`, QC tables under `outputs/`, and `results/metrics.csv` plus `index.html` beneath the labeled `fixture_archive/`. To run one step, replace `all` with `3a`, `5c`, `5d`, `8`, `8a`, `9a`, `9b`, `10`, `11` or `12`, in that order. [expected.json](expected.json) defines the reference values.

## Real public-image example

Supply the CC0 files listed in the [OpenNeuro ds000030 1.0.0 manifest](public_dataset.json) outside the repository, preserving their relative paths. Requires Docker and your own FreeSurfer license. Imaging can take hours; this is separate from the offline check.

```sh
export PUBLIC_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/adni-public.XXXXXX")/run"
export FS_LICENSE=/ABS/freesurfer/license.txt
python support/reproducibility/00_22_run_public_example.py fetch --root "$PUBLIC_ROOT" --cache-dir /ABS/ds000030-1.0.0
python support/reproducibility/00_22_run_public_example.py pull --root "$PUBLIC_ROOT" --execute
python support/reproducibility/00_22_run_public_example.py mriqc --root "$PUBLIC_ROOT" --execute
python support/reproducibility/00_22_run_public_example.py fmriprep --root "$PUBLIC_ROOT" \
  --license "$FS_LICENSE" --ants-verbose --execute
python support/reproducibility/00_22_run_public_example.py motion --root "$PUBLIC_ROOT" --execute
python support/reproducibility/00_22_run_public_example.py xcpd --root "$PUBLIC_ROOT" \
  --license "$FS_LICENSE" --execute
python support/reproducibility/00_22_run_public_example.py export --root "$PUBLIC_ROOT"
```

`fetch` verifies the supplied files before staging them. To download them explicitly, replace `--cache-dir /ABS/ds000030-1.0.0` with `--source remote`. `pull` downloads pinned containers. MRIQC and fMRIPrep use their image defaults. The XCP-D command creates `$PUBLIC_ROOT/templateflow/` for its own cache. Omit `--execute` from a processing command to preview it. The execution BIDS sidecar omits two short ontology IDs. The input manifest records the original values required to trace that adaptation.

| Location under PUBLIC_ROOT | Result |
|---|---|
| `derivatives/mriqc/` | IQMs and native HTML reports |
| `derivatives/fmriprep/` | Volumes, surfaces/CIFTI, confounds and FreeSurfer outputs |
| `qc/8/`, `qc/8a/` | Motion and retained-duration summaries |
| `xcpd/derivatives/` | Denoised BOLD, ROI/FC, ReHo/ALFF and HTML reports |
| `analysis/` | Analysis tables and a labelled Pearson matrix from the stage 05 writers |
| `logs/`, `comparison_identity.json` | Execution records, images, source and settings |

Profile: fMRIPrep 25.2.7, sessionwise anatomy, FreeSurfer/CIFTI, SyN-SDC; XCP-D 26.2.0, 36P/GSR, FD 0.3 mm, minimum 240 s. [Seed 1123 and OMP1](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_01_fixed_seed_settings.md) apply. The public sample does not supply ADNI clinical/source-QC evidence or final research inclusion.

## Compare two runs

Use the same source revision, inputs, images and settings. Set `PUBLIC_ROOT_2` to a completed second run:

```sh
export PUBLIC_ROOT_2=/ABS/second-public-run
python support/reproducibility/00_23_compare_outputs.py "$PUBLIC_ROOT" "$PUBLIC_ROOT_2" \
  --mode public --atol 1e-6 --rtol 1e-5 --report "$PUBLIC_ROOT/comparison.json"
```

The JSON reports exact matches, differences within tolerance or failures for numerical NIfTI/TSV outputs. Use `--mode synthetic` for two toy runs. Tolerances are engineering comparison settings, not validated scientific-equivalence margins; surface/CIFTI equivalence needs separate checks.

The committed reference covers synthetic results. A full public-image and cross-machine imaging baseline has not been established by this example kit.
