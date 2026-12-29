# Historical converted-image QC

This document records the former Clinica-era method for joining DICOM/BIDS metadata and applying scan/session heuristics. Its reported outputs were a mastersheet, `final_heuristics.tsv`, `missing_t1w.tsv` and `missing_data.tsv`.

The method is archived and is not part of current execution. Its code and related records are under [`legacy/clinica`](../). Do not follow old installation commands or treat its outputs as current binding evidence. Current selected-pair verification is in [Step 4A](../../../🔴04-preprocessing-fMRIPrep/a-preparation/docs/02_08_verify_image_pairs.md#bind-an-existing-dataset).

<a id="evidence-and-limits"></a>

## Evidence and limits

Historical sources: [Rutherford et al. (2026)](https://doi.org/10.21203/rs.3.rs-11132707/v1) and [Arani et al. (2024)](https://doi.org/10.1002/alz.14162). These references provide historical method context; they do not certify the current configuration or any individual image as analysis-ready. The parameter boundary note is retained in the [stage evidence register](../../../support/docs/00_09_stage_evidence.md#historical-method-5--archived-clinica-conversion-review).
