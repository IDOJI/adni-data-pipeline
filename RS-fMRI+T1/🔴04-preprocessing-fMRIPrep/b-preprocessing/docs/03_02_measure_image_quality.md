# MRIQC reports and cohort outliers

[Step 4B](../README.md#run) runs MRIQC automatically. For a manual pair, use the commands below to generate T1w and BOLD metrics (IQMs) and HTML reports.

## Prepare one verified pair

From `RS-fMRI+T1/`, set the [manual paths](../../../🔴00-installation/docs/00_02_manual_setup.md#paths-for-a-manual-run). Use a [Step 4A receipt](../../a-preparation/docs/02_08_verify_image_pairs.md), an eligible `EPI_KEY` from `04.epi-execution-manifest.csv` and a fresh `$RESULTS` outside BIDS. Reuse an existing matching `$CFG` and intake decision if available.

```sh
RECEIPT="$ADNI_WORK_DIR/Step04A_preparation/binding/07.binding-receipt.json"
EPI_KEY="replace-with-verified-key"
python - <<'PY'
import json, os, yaml
from pathlib import Path

data, out = Path(os.environ["DATA"]), Path(os.environ["RESULTS"])
example = Path("🔴04-preprocessing-fMRIPrep/b-preprocessing/code/config/local_batch.seeded.example.json")
cfg = json.loads(example.read_text())["preprocessing_template"]
cfg["freesurfer_license"] = str(data / "license.txt")
with (out / "preprocessing.yaml").open("x") as stream:
    yaml.safe_dump(cfg, stream)
PY
```

The [pair runner](../code/optional/sessionwise/02_22_prepare_seeded_pair.py) checks hashes and isolates the pair. Set `CFG` to `$RESULTS/pair/verified-config.yaml` and `CASE` to `$RESULTS/pair/processing`.

```sh
python 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/optional/sessionwise/02_22_prepare_seeded_pair.py prepare \
  --receipt "$RECEIPT" --epi-key "$EPI_KEY" --runtime "$RESULTS/pair" \
  --template "$RESULTS/preprocessing.yaml" &&
python 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/optional/sessionwise/02_22_prepare_seeded_pair.py intake --config "$CFG"
```

Proceed only if `strict_upstream_eligible` is true for the intended session in `$CASE/results/step5/intake_decisions.tsv`. Otherwise inspect `phase_supported_upstream` and `failed_checks`.

## Run MRIQC for one pair

Preview the Docker command. Confirm the participant, session and both modalities before running it.

```sh
python 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/optional/sessionwise/02_22_prepare_seeded_pair.py dry-run --stage mriqc --config "$CFG"
```

```sh
python 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/optional/sessionwise/02_22_prepare_seeded_pair.py run --stage mriqc --config "$CFG"
```

Before [fMRIPrep](03_04_process_sessionwise.md), review `$CASE/derivatives/mriqc/` and verify the latest `run.json` under `$CASE/logs/` shows `execution_completed_QC_required`, `exit_code: 0` and `input_unchanged: true`. For a separate YAML, use the [standalone runner](03_04_process_sessionwise.md#standalone-configuration).

## Fit cohort IQM thresholds

Fit the full reference population with a private cohort configuration and a new output folder. [Install R dependencies](../../../🔴00-installation/docs/step7_r_packages.md), including `rrobot` with `SHASH_out(..., iso_seed=...)`.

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

Synthetic checks cover missing or invalid values, thresholds and T1 rows. Real-cohort SHASH fitting and inclusion require separate review.

[Esteban et al. (2017)](https://doi.org/10.1371/journal.pone.0184661) · [Rutherford et al. (2026), preprint](https://doi.org/10.21203/rs.3.rs-11132707/v1) · [Evidence and project policy](../../../support/docs/00_09_stage_evidence.md#stage-6)
