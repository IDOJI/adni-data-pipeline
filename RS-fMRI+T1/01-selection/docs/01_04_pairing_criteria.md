# 01 · Pairing criteria and evidence

## Selection checkpoints and their evidence

The project applies these checks before downloading images. [Evidence register](../../support/docs/00_09_stage_evidence.md)

| Check | Project rule | Evidence |
|---|---|---|
| Identity | Match Image ID, participant, acquisition date, modality and available series UID. Keep visit codes for traceability. | [ADNI Image IDs](../../support/docs/00_09_stage_evidence.md#a10) · [Visit codes](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=2126) |
| Series | Require T1w or BOLD with a resting-state description. Exclude perfusion, diffusion, scouts and confirmed MoCoSeries. Hold ambiguous descriptions. | [Arani et al. (2024), §§2.6–2.8](https://doi.org/10.1002/alz.14162) |
| Phase and scanner | Select ADNI GO/2/3 pairs. Hold unsupported phases and conflicts in phase, manufacturer, scanner model or field strength. | [ADNI4 ARC](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=2541) · [BIDS metadata](https://doi.org/10.1038/sdata.2016.44) |
| Quality | Require passing Mayo grades for both scans and a passing NFQ grade for EPI. Use the Mayo chosen-series flag separately in ranking. | [T1 grades](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=89) · [Chosen series](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=454) · [NFQ](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=1822) |

## Rank T1w candidates

1. Start with eligible T1w scans from the same participant. If any were acquired on the EPI date, rank only those.
2. Prefer documented QC. For cross-date candidates, next prefer the smallest absolute gap, whether T1w came earlier or later.
3. Prefer the Mayo-selected series, then the lowest quality grade number. Keep all top ties for review.

The default search covers all supplied dates. The 28-day clinical window applies later to clinical assessments. Acceleration and Image ID have no ranking weight. [ADNI anatomical references](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=434) · [Clinical intervals](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=2401)

## Evidence limits

ADNI guidance allows nearby anatomy without specifying a universal maximum gap. The ranking above is a project decision. Rutherford et al. describe same-session anatomy and a separate clinical interval in their 2026 preprint. [Rutherford et al., Results and Step 9](https://doi.org/10.21203/rs.3.rs-11132707/v1)

Selected pairs still require conversion, BIDS verification and imaging QC. Synthetic tests cover ranking and file consistency. Anatomical suitability and clinical eligibility require later review. [Conversion background](https://doi.org/10.3389/fninf.2021.689675) · [Validation history](../../support/docs/00_10_validation.md)
