# Stage 5.D — Verify and prepare one EPI–T1 pair

[Stage 02 conversion and binding commands](../README.md)

The [direct converter](02_04_convert_dicom.md) writes the required conversion fingerprints during stage 2.

For existing BIDS, put the independent conversion hashes in `review/conversion-hashes.csv` inside the study or pass `--evidence "/path/to/conversion-hashes.csv"` to `bind`. For an external BIDS directory, use the study folder as the positional argument and add `--bids "/path/to/rawdata"`. Use `--selection` for a selection receipt outside the study.

Start here for an ADNI resting-state EPI and selected T1w that have passed source review. The binding program checks participant, scan date, image IDs, series UIDs, hashes and headers. It checks the BOLD phase-encoding axis/sign (`PhaseEncodingDirection`) and the acquisition time of each slice (`SliceTiming`) separately.

## 1. Choose the binding receipt

Set [your two paths](../../support/docs/00_03_installation.md#paths-for-a-manual-run) first. If you already have a receipt, set `RECEIPT` to that file. Its referenced source files, manifests and validation code must still be accessible at the recorded paths.

```sh
export RECEIPT="$DATA/binding/07.binding-receipt.json"
```

### Create a binding receipt from source evidence

Set `STEP3B` to the output directory from a fresh [3.B selection](../../01-selection/docs/01_03_pair_epi_t1w.md). Adjust the BIDS and conversion-evidence paths to your inputs. `images` is the candidate image registry; `epi_manifest` lists proposed EPI/T1 pairs; `pairing_receipt` authenticates those two tables. `hash_evidence` contains independent conversion fingerprints with `SOURCE_PTID`, `STUDY_DATE`, `MODALITY`, `SOURCE_IMAGE_ID` and `NIFTI_SHA256`. `bids_roots` points to the dataset containing the actual NIfTI files and sidecars. The hash evidence must independently link each converted file to its source image. The JSON and binding audits go under `RESULTS`.

```sh
export STEP3B="$DATA/qc/step3b"
python - <<'PY'
import json, os
from pathlib import Path
data, out = Path(os.environ["DATA"]), Path(os.environ["RESULTS"])
selection = Path(os.environ["STEP3B"])
cfg = dict(images=str(selection/"00.candidate-images.csv"),
           epi_manifest=str(selection/"04.epi-analysis-manifest.csv"),
           pairing_receipt=str(selection/"07.run-manifest.json"), bids_roots=[str(data/"rawdata")],
           hash_evidence=[str(data/"hash-evidence.csv")], output_dir=str(out/"binding"))
with (out/"binding.json").open("x") as f:
    json.dump(cfg, f, indent=2)
PY
```

```sh
python 03-bids/code/bids_identity/02_26_bind_pairs.py --config "$RESULTS/binding.json" &&
export RECEIPT="$RESULTS/binding/07.binding-receipt.json"
```

## 2. Prepare a private runtime

The preparation template supplies two host paths, `source_templateflow` and `freesurfer_license`. The published seed, images, output spaces and thread settings come from the [seeded configuration](../../04-preprocessing/code/sessionwise_preprocessing/local_batch.seeded.example.json). Run this block once for the new results folder.

```sh
python - <<'PY'
import json, os, yaml
from pathlib import Path
data, out = Path(os.environ["DATA"]), Path(os.environ["RESULTS"])
cfg = json.loads(Path("04-preprocessing/code/sessionwise_preprocessing/local_batch.seeded.example.json").read_text())["preprocessing_template"]
cfg.update(source_templateflow=str(data/"templateflow"), freesurfer_license=str(data/"license.txt"))
with (out/"preprocessing-template.yaml").open("x") as f:
    yaml.safe_dump(cfg, f)
PY
```

The next block selects the sole eligible `epi_key`. If several are listed, use `export EPI_KEY='your exact listed key'` and rerun this block. The guard revalidates the selection and copies the two compressed images and their JSON sidecars into the [paired session used for preprocessing](../../04-preprocessing/README.md#paired-session-at-data).

```sh
PAIR_KEY=$(python - "$RECEIPT" <<'PY'
import json, os, sys
from pathlib import Path
proof = json.loads(Path(sys.argv[1]).read_text())
plans = json.loads(Path(proof["outputs"]["plans"]["path"]).read_text())
keys = [p["epi_key"] for p in plans if p["preprocessing_ready"]]
key = os.environ.get("EPI_KEY")
if key is None and len(keys) == 1:
    key = keys[0]
if key not in keys:
    sys.exit(f"Select one verified EPI_KEY from {keys}")
print(key)
PY
) &&
python 03-bids/code/bids_identity/02_22_prepare_seeded_pair.py prepare \
  --receipt "$RECEIPT" --epi-key "$PAIR_KEY" --runtime "$RESULTS/pair" \
  --template "$RESULTS/preprocessing-template.yaml"
```

## 3. Check intake

`CFG` points to the generated `pair/verified-config.yaml`. The guard rechecks the files; intake evaluates the scan protocol. Continue to [6 · MRIQC](../../04-preprocessing/docs/03_02_measure_image_quality.md) when `strict_upstream_eligible` is `True`. A held pair has details in `failed_checks`.

```sh
python 03-bids/code/bids_identity/02_22_prepare_seeded_pair.py check --config "$CFG" &&
python 03-bids/code/bids_identity/02_22_prepare_seeded_pair.py intake --config "$CFG" &&
cat "$CASE/results/step5/intake_decisions.tsv"
```

The template uses [seed 1123 and OMP1](../../04-preprocessing/docs/03_01_fixed_seed_settings.md). Unresolved identity or source-review cases stay held.

## Readiness boundary

Binding verifies the exact EPI and proposed T1, including actual dates, unique UIDs, independent NIfTI hashes and BIDS header consistency. It checks source eligibility for both modalities and rejects duplicate EPI image assignments. A BIDS file with the same visit label is not a replacement for a missing proposed Image ID.

Scan-level source/JSON contradictions and scanner differences across EPI and T1 block execution. Both physical files must report comparable manufacturer and field strength; model is compared when available and otherwise recorded as unknown. Compare normalized vendor names and numeric strengths. A scanner match is not registration QC. Rebuild old 3.B v1 and 5.D receipts before using this path; unversioned Research pairing receipts still require the current physical checks.

The Image ID mapping produced by Stage 1 identifies each eligible same-day or cross-date pair. The binder checks both dates against the source acquisitions, exact Image IDs and series UIDs, hashes, scan headers, physical scanner evidence, documented EPI QC and protocol scope. Each reused T1 is resolved at its own pair's path. Top ties and outstanding source-review flags are recorded as held. Earlier binding receipts use their original validator and eligibility rules. [Pairing criteria](../../01-selection/docs/01_04_pairing_criteria.md)

`PREPROCESSING_READY` is a technical handoff decision. `ANALYSIS_READY` remains false; anatomical quality, BOLD–T1 registration, denoising, motion/coverage checks and clinical/final inclusion still require their respective stages. Original acquisition dates and source provenance remain unchanged.

Prepare one runtime per EPI key. The [local batch](../../04-preprocessing/docs/03_09_run_local_batch.md) accepts a separately verified handoff with one pair per participant.

## Evidence and limits

Sources: [ADNI FAQ answers](https://adni.loni.usc.edu/help-faqs/faqs/); [ADNI EPI–T1 pairing answer](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=434); [Gorgolewski et al. (2016)](https://doi.org/10.1038/sdata.2016.44). The [Stage 5.D evidence record](../../support/docs/00_09_stage_evidence.md#stage-5-d) identifies the relevant answer/section and separates direct evidence from project policy and engineering controls. These references do not certify the current configuration or any individual image as analysis-ready.
