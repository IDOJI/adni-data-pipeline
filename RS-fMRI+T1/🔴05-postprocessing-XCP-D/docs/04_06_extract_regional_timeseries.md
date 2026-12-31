# Regional BOLD time series

Extract regional means and coverage from reviewed XCP-D BOLD with another atlas.

## Prepare a reviewed run

[Install the atlas](04_03_choose_atlas.md) and [map the run and retained frames](04_05_map_frames_and_runs.md). Use the frame map for censoring and the run link for rewritten labels. Require one retained record. Pending decisions remain pending.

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

Check `timeseries.tsv`, `labels.tsv`, `frames.tsv`, `atlas_on_bold_grid.nii.gz` and `roi_coverage.tsv`. Both BOLD-grid and source-volume mask coverage must reach 0.5.

Check `artifact.json` for `extracted_qc_pass` and the separate `inclusion_status`. A `failed_qc` result writes evidence and exits with code 2. For low coverage, [compare BOLD and anatomical masks](../code/optional/atlas_bold/04_12_diagnose_coverage.py) on the same grid. The diagnostic preserves the original QC decision.

## Evidence

[Schaefer et al. (2018)](https://doi.org/10.1093/cercor/bhx179); [Mehta et al. (2024)](https://doi.org/10.1162/imag_a_00257). The [atlas evidence record](../../support/docs/00_09_stage_evidence.md#stage-11) distinguishes published methods from project safeguards. Review registration and eligibility for each run.
