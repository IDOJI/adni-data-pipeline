# Verify the download list

## Compare counts and IDs

1. Match the reported pair count to `metadata/selected_subject_list.csv` and `metadata/bids_session_mapping.tsv`. Each row represents one EPI–T1w pair.
2. Check the distinct Image IDs against `Step01_selection/images/09.download-candidates.txt`. A shared T1w appears once in the download list.
3. For a missing pair, read the blockers in `Step01_selection/images/05.pairing-review.csv`. Check the [scan grades](01_02_check_source_quality.md) and [candidate ranks](01_03_pair_epi_t1w.md).

## Keep the selection reproducible

Keep `Step01_selection/images/07.run-manifest.json` with its outputs. Use a new study folder when changing input CSVs.

[Try a worked example](../../support/reproducibility/00_07_run_examples.md#offline-image-id-pairing-example) · [Run Step 1](../README.md#run)
