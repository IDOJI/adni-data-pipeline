# Regional BOLD time series

Use this optional route to extract mean signals with another atlas after imaging and clinical review. The extractor preserves the XCP-D outputs and uses the existing denoised signal. It computes regional means and coverage only.

## Prepare a reviewed run

[Install the atlas](04_03_choose_atlas.md) and [map the run and retained frames](04_05_map_frames_and_runs.md). Use the frame map for censored data and the run link for rewritten audit session labels. The inclusion gate accepts a unique retained record for the BOLD run. Pending records stay pending. Held and excluded records cannot pass this gate.

## Extract signals

Work from `RS-fMRI+T1/` with the same `audit`, `inclusion` and `image_id` values used for the run link. Set `mask` to the matching binary brain mask on the BOLD grid, with its full BIDS filename. The example selects CBIG Schaefer 400 in MNI152NLin6Asym.

```sh
mask="/absolute/path/to/your/matching_brain_mask.nii.gz"
link="$audit/bids-link"
bold=$(python - "$link/artifact.json" <<'PY'
import json, sys
with open(sys.argv[1]) as f:
    record = json.load(f)
image, = [path for path, digest in record["inputs_sha256"].items()
          if digest == record["summary"]["bold_sha256"] and path.endswith((".nii", ".nii.gz"))
          and "_desc-denoised_" in path]
print(image)
PY
) &&
python 🔴05-postprocessing-XCP-D/code/optional/atlas_bold/04_11_extract_atlas_signals.py extract \
  --bold "$bold" --mask "$mask" --input-kind denoised \
  --atlas cbig_Schaefer2018_400Parcels_7Networks_order_FSLMNI152_2mm \
  --space MNI152NLin6Asym --resample-labels --min-coverage 0.5 \
  --inclusion "$inclusion" --image-id "$image_id" \
  --frame-map "$audit/acquisition-map" --run-link "$link" \
  --output-dir "$audit/Schaefer400"
```

`--resample-labels` uses nearest-neighbor resampling within the same template space. The extractor verifies the run link, Image ID and BOLD hash against the audit.

## Check coverage

Review `timeseries.tsv` with `labels.tsv` for parcel names and `frames.tsv` for acquisition indices. Inspect `atlas_on_bold_grid.nii.gz` and `roi_coverage.tsv`. The 0.5 threshold applies to both mask coverage on the BOLD grid and the masked fraction of the source parcel volume.

Check `artifact.json` for `extracted_qc_pass` and the separate `inclusion_status`. A `failed_qc` result writes evidence and exits with code 2. For low coverage, [compare BOLD and anatomical masks](../code/optional/atlas_bold/04_12_diagnose_coverage.py) on the same grid. The diagnostic preserves the original QC decision.

## Evidence

[Schaefer et al. (2018)](https://doi.org/10.1093/cercor/bhx179); [Mehta et al. (2024)](https://doi.org/10.1162/imag_a_00257). The [atlas evidence record](../../support/docs/00_09_stage_evidence.md#stage-11) distinguishes published methods from project safeguards. Review registration and eligibility for each run.
