# Trace a BOLD–T1w pair

## Find the candidates

In `Step01_selection/2.selected-data/`, look up the BOLD scan’s Image ID in `03.epi-t1-candidates.csv`. Each row links it to one T1w from the same participant. Compare `REFERENCE_ELIGIBLE`, `METADATA_PRIORITY_RANK` and `REVIEW_FLAGS` against the [ranking rules](01_04_pairing_criteria.md#rank-t1w-candidates). The full T1w pool is in `02.t1-reference-pool.csv`.

## Check the decision

- `04.epi-analysis-manifest.csv` records the top candidates for each BOLD scan. A tie or unresolved check sends the row to `05.pairing-review.csv`.
- `00.candidate-images.csv` records the scan-level decision. Only images with `PAIR_SELECTED=True` enter the study download list. Use `08.collection-row-audit.csv` to trace an image back to its collection row.
- `01.pairing-policy.json` records the ranking policy. `06.summary.json` gives the counts.

## Read the session mapping

In `Step01_selection/2.selected-data/bids_session_mapping.tsv`, `ses-EPII801449T1I902451` identifies BOLD scan I801449 and T1w I902451. For the synthetic scans on January 1 and January 4, `interval_days` is 3. It is zero for same-day pairs and negative when T1w comes first. The original visit labels remain separate.

[ADNI visit codes](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=2126) · [T1w selection](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=434) · [Pairing evidence](../../support/docs/00_09_stage_evidence.md#stage-3-b)
