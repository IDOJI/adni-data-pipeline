# MRIQC reports and cohort outliers

[Step 4B](../README.md#run) runs MRIQC automatically. Use the commands below for a separate manual pair. MRIQC produces T1w and BOLD image quality metrics (IQMs) and HTML reports.

## Prepare one verified pair

Set the [manual paths](../../../🔴00-installation/docs/00_02_manual_setup.md#paths-for-a-manual-run) and work from `RS-fMRI+T1/`. The example uses the default receipt under `$ADNI_WORK_DIR`. For a new case, set `RECEIPT` to the [Step 4A binding receipt](../../a-preparation/docs/02_08_verify_image_pairs.md) and copy one eligible `EPI_KEY` from `04.epi-execution-manifest.csv`. Use a fresh `$RESULTS` outside the BIDS tree. Skip preparation if you already have the matching `$CFG` and intake decision.

```sh
RECEIPT="$ADNI_WORK_DIR/02-bids/binding/07.binding-receipt.json"
EPI_KEY="replace-with-verified-key"
python - <<'PY'
import json, os, yaml
from pathlib import Path

data, out = Path(os.environ["DATA"]), Path(os.environ["RESULTS"])
example = Path("🔴04-preprocessing/b-preprocessing/code/sessionwise_preprocessing/local_batch.seeded.example.json")
cfg = json.loads(example.read_text())["preprocessing_template"]
cfg.update(source_templateflow=str(data / "templateflow"), freesurfer_license=str(data / "license.txt"))
with (out / "preprocessing.yaml").open("x") as stream:
    yaml.safe_dump(cfg, stream)
PY
```

The [pair runner](../../a-preparation/code/bids_identity/_02_22_prepare_seeded_pair.py) verifies the source hashes, isolates the pair and writes `$RESULTS/pair/verified-config.yaml`. Confirm `CFG` points to that file and `CASE` to `$RESULTS/pair/processing`.

```sh
python 🔴04-preprocessing/a-preparation/code/bids_identity/_02_22_prepare_seeded_pair.py prepare \
  --receipt "$RECEIPT" --epi-key "$EPI_KEY" --runtime "$RESULTS/pair" \
  --template "$RESULTS/preprocessing.yaml" &&
python 🔴04-preprocessing/a-preparation/code/bids_identity/_02_22_prepare_seeded_pair.py intake --config "$CFG"
```

Proceed only if `strict_upstream_eligible` is true for the intended session in `$CASE/results/step5/intake_decisions.tsv`. Otherwise inspect `phase_supported_upstream` and `failed_checks`.

## Run MRIQC for one pair

Preview the Docker command. Confirm the participant, session and both modalities before running it.

```sh
python 🔴04-preprocessing/a-preparation/code/bids_identity/_02_22_prepare_seeded_pair.py dry-run --stage mriqc --config "$CFG"
```

```sh
python 🔴04-preprocessing/a-preparation/code/bids_identity/_02_22_prepare_seeded_pair.py run --stage mriqc --config "$CFG"
```

Open the reports under `$CASE/derivatives/mriqc/`. Before [running fMRIPrep](03_04_process_sessionwise.md), check the latest MRIQC `run.json` under `$CASE/logs/` for `execution_completed_QC_required`, `exit_code: 0` and `input_unchanged: true`. A separately maintained YAML uses the [standalone runner](03_04_process_sessionwise.md#standalone-configuration).

## Fit cohort IQM thresholds

Fit the full reference population with a private cohort configuration and a new output folder. [Install R dependencies](../../../🔴00-installation/docs/00_01_software.md#r-packages), including `rrobot` with `SHASH_out(..., iso_seed=...)`.

```sh
python support/workflow/_00_19_iqm_seeded.py --config "$DATA/config/iqm-cohort.yaml" \
  --out-dir "$RESULTS/iqm-cohort" --execute
```

Preserve every observed `sub`/`ses` row, including incomplete modalities, for [Step 7](../../../🔴07-quality-control/README.md). A numerical fitting error stops the run.

| `excluded_any` | `qc_status_any` | Interpretation |
|---|---|---|
| `TRUE` | `excluded` | A known outlier remains excluded even with other metrics missing. |
| `FALSE` | `included` | All required metrics and fitted thresholds are finite and the metrics fall within bounds. |
| `NA` | `missing` | Keep unresolved. Inspect `qc_metrics_complete`, `qc_missing_metrics` and `qc_invalid_thresholds`. |

Synthetic R checks use fixed thresholds for `NA`, `NaN`, both infinities, invalid thresholds, missing T1 rows and failures alongside missing metrics. They leave real-cohort SHASH estimation and research inclusion unverified.

[Esteban et al. (2017)](https://doi.org/10.1371/journal.pone.0184661) · [Rutherford et al. (2026), preprint](https://doi.org/10.21203/rs.3.rs-11132707/v1) · [Evidence and project policy](../../../support/docs/00_09_stage_evidence.md#stage-6)
