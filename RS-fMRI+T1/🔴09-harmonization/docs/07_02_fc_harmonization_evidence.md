# Evaluate scanner harmonization

[Step 9 workflow](07_01_fit_fc_harmonization.md) · Evidence reviewed on 2026-11-28

## Scope

Step 9 compares participants using one eligible scan per person. It fits edgewise ComBat to Fisher-z connectivity from the archived XCP-D 4S256 atlas. The model adjusts differences across scanner groups. It leaves the BOLD time series unchanged.

Keep the original connectivity. Use a fixed atlas, ROI order, template and denoising profile. Analyze aCompCor and 36P/GSR separately. A single scanner group cannot support this comparison.

## ADNI batch and covariate design

Check how site, physical scanner, vendor, model, field strength, software, protocol, phase, TR and multiband status overlap with the biological variables. A vendor can span sites or coincide with phase. Very specific groups can leave too few observations. Document the grouping decision and inspect confounding with diagnosis.

| Question | Design decision |
|---|---|
| Compare CN, MCI and AD | Preserve age, sex and diagnosis in one common model. Justify extra covariates such as education and APOE4. Record missingness and the effect of interest. |
| Predict disease | Exclude the target and future information. Split by participant. Fit all learned preprocessing inside training folds and apply frozen parameters to compatible held-out scans. Evaluate new scanners separately. |
| Model nonlinear age effects | Consider ComBat-GAM only when the age range, overlap and diagnostics support it. Check the range of held-out data. |
| Study repeated visits | Prespecify participant effects and trajectories. Applying a baseline fit alone does not model within-person change. |

Avoid redundant batch and phase indicators. Perfectly confounded effects cannot be separated by adding more covariates.

## Harmonization evaluation and acceptance

Compare adjusted connectivity with the unadjusted baseline. Define study-specific criteria before comparing methods.

- **Inputs** — Verify atlas and edge order, orientation, finite values, participant identity, covariates, batch counts and design rank.
- **Scanner effects** — Compare edge distributions, location, scale and residual site predictability. Use independent evaluation where possible. A nonsignificant site test alone is insufficient.
- **Biological effects** — Compare prespecified age and diagnosis associations, effect sizes, stability and held-out performance.
- **Networks** — Compare community assignments and graph metrics using fixed rules for negative edges, thresholds and density.
- **Matrices** — Check positive semidefiniteness when required downstream. Edgewise adjustment can violate it even after restoring symmetry and inverse Fisher transformation. Validate any repair separately. [Chen et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC9202339/)
- **Records** — Keep the original FC, fitted model, batch labels, covariate encoding, edge map, training membership, versions, diagnostic report and reasons for held or failed records outside Git.

Harmonization cannot restore a missing ROI or correct misregistration or signal dropout. Motion, coverage and clinical checks still apply, including the nearest assessment within 28 days and review of pending cases.

## Direct ADNI evidence

### Blujus et al. (2026)

[The Impact of Denoising Approaches on the Relationship Between Alzheimer's Disease Diagnostic Status and Network Topology Measures](https://doi.org/10.1002/hbm.70622) applied R ComBat to the unique upper-triangle edges of Power 264 Pearson matrices after Fisher transformation. The authors grouped ADNI-2/3 scans by GE, Philips and Siemens, preserved age, sex, diagnosis, APOE4 and education, and reconstructed symmetric matrices for graph analysis.

- **Unresolved sample size** — The [article](https://onlinelibrary.wiley.com/doi/full/10.1002/hbm.70622) reports a 34,716 × 156 input matrix. Both the clinical counts (60 CN, 55 MCI, 38 AD) and manufacturer counts total 153.
- **Interpretation** — Edges associated with scanner fell from about 1–37% to 0% in the FDR-controlled tests. Philips scans came from ADNI-2 and GE/Siemens scans from ADNI-3, limiting separation of scanner and phase effects.

### Other studies

These studies support evaluating ComBat as a baseline. They do not establish a universal best method or how often each method is used.

- [Gao et al. (2023)](https://doi.org/10.1016/j.neuroimage.2023.120277) used R neuroCombat for white–gray matter connectivity in ADNI-2/3, BLSA and OASIS-3 while preserving age and sex.
- [Zhang et al. (2026)](https://doi.org/10.1002/alz.71891) studied regional excitation–inhibition ratios in ADNI. Those estimates differ from pairwise FC edges.
- [Yu et al. (2018)](https://doi.org/10.1002/hbm.24241) found reduced site effects and retained age associations in four-site FC data. Results varied by atlas and metric.
- [Chen et al. (2022)](https://doi.org/10.1016/j.neuroimage.2022.119198) compared FC-ComBat, Block-ComBat and FC-CovBat for community analyses.
- [Wang et al. (2023)](https://doi.org/10.1016/j.neuroimage.2023.120089) compared 11 resting-state methods and reported favorable SMA performance.

## Software and reviewed versions

The pipeline calls Python [neuroCombat](https://github.com/Jfortin1/neuroCombat). It expects features × scans with explicit categorical and continuous covariates. [Reviewed version](https://github.com/Jfortin1/neuroCombat/blob/ac82a067412078680973ddf72bd634d51deae735/README.md)

| Alternative | Use and constraints |
|---|---|
| [neuroCombat R](https://github.com/Jfortin1/neuroCombat_Rpackage) · [version](https://github.com/Jfortin1/neuroCombat_Rpackage/blob/fbec46a61bc92bedb450b0e44addae4ce6afa934/README.md) | Features × scans and a biological design matrix via `mod`. Used by Gao et al. |
| [neuroHarmonize](https://github.com/rpomponio/neuroHarmonize) · [version](https://github.com/rpomponio/neuroHarmonize/blob/22c550b68e8413f5a64b279afb7e6796185f6a0d/README.md) | Scans × features and `SITE`. Optional GAM and separate `harmonizationLearn` and `harmonizationApply`. Check [holdout constraints](https://github.com/rpomponio/neuroHarmonize#applying-pre-trained-models-to-new-data) and the [structural MRI study](https://doi.org/10.1016/j.neuroimage.2019.116450). |
| [FCHarmony](https://github.com/andy1764/FCHarmony) · [version](https://github.com/andy1764/FCHarmony/blob/a31b96b9d7b993e7a68f846155fbbdde5131cd8e/README.md) | R implementations of `fcComBat`, `blComBat` and `fcCovBat` for network comparisons. See [CovBat](https://github.com/andy1764/CovBat_Harmonization). |
| [longCombat](https://github.com/jcbeer/longCombat) | Repeated observations with participant effects. [Beer et al.](https://doi.org/10.1016/j.neuroimage.2020.117129) used ADNI cortical thickness. Validate separately for FC. |
| [SMA](https://github.com/hzhoustat/PNAS2018) | [Wang’s scripts](https://github.com/Chaogan-Yan/PaperScripts/tree/master/WangYW_2023_NeuroImage) combine MATLAB, R and Python. |

## Proposed support for other atlases

[Independent atlas extraction](../../🔴05-postprocessing-XCP-D/docs/04_06_extract_regional_timeseries.md) currently stops at regional signals. A future adapter would need these checks before fitting FC.

1. Join `timeseries.tsv`, `labels.tsv`, `frames.tsv`, `roi_coverage.tsv` and `artifact.json` by run. Keep the atlas ID, hash, space, BOLD hash, processing profile, eligibility and frame mapping.
2. Specify whether a row represents a run, visit or participant. Define any aggregation and retain participant IDs for repeated scans and train/test splits.
3. Record missing, nonfinite and constant signals, retained frames and duration. Keep undefined correlations missing. Treat the configurable 0.5 coverage value as a review flag.
4. Use one fixed off-diagonal Pearson edge map. There are 79,800 unique edges for 400 ROIs and 34,716 for 264. Preserve raw and Fisher-z values. Document handling of exact ±1 before transformation.
5. Keep the original gaps between retained frames. Temporal filtering, spectral and lag calculations require a timing-aware design. Avoid repeating upstream denoising.
6. Proposed outputs include `fc_r`, `fc_z_edges`, `edge_index.tsv`, `observations.tsv` and a record of settings, hashes, missingness and status.

Check equivalence of atlas, estimator, ROI order, retained samples and denoising before reusing another FC file.
