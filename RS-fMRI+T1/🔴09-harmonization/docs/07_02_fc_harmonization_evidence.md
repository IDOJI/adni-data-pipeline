# Evaluate scanner harmonization

[Step 9 workflow](07_01_fit_fc_harmonization.md) · Evidence reviewed on 2026-11-28

## Scope

Step 9 adjusts Fisher-z edges from archived XCP-D 4S256 connectivity for one scan per participant. Keep original FC and BOLD time series. Fix atlas, ROI order, template and denoising profile. Analyze aCompCor and 36P/GSR separately.

## ADNI batch and covariate design

Document scanner groups and their overlap with diagnosis and other covariates. Check site, vendor, model, field strength, software, protocol, phase, TR and multiband status. Small groups and scanner–phase confounding limit inference.

| Question | Design decision |
|---|---|
| Compare CN, MCI and AD | Preserve age, sex and diagnosis. Justify education or APOE4. Record missingness and the target effect. |
| Predict disease | Exclude targets and future data. Split by participant. Fit within training folds and freeze parameters for compatible holdouts. Evaluate new scanners separately. |
| Model nonlinear age effects | Check age overlap, diagnostics and holdout range before ComBat-GAM. |
| Study repeated visits | Prespecify participant effects and trajectories for within-person change. |

Avoid redundant batch and phase indicators. Perfect confounding prevents separate estimates.

## Harmonization evaluation and acceptance

Define acceptance criteria in advance. Compare adjusted and original connectivity.

- **Inputs** · Check atlas, edge order, orientation, finite values, identity, covariates, group sizes and rank.
- **Scanner effects** · Compare edge distributions, location, scale and residual site predictability. Prefer independent evaluation. A nonsignificant site test alone is insufficient.
- **Biological effects** · Check age and diagnosis associations, effect sizes, stability and held-out performance.
- **Networks** · Compare communities and graph metrics with fixed rules for negative edges, thresholds and density.
- **Matrices** · Edgewise adjustment can break positive semidefiniteness even after symmetrizing and reversing Fisher transformation. Check eigenvalues when required and validate repairs separately. [Chen et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC9202339/)
- **Records** · Keep original FC, model, batches, covariate encoding, edge map, training membership, versions, diagnostics and exclusion reasons outside Git.

Review motion, coverage, registration, signal dropout, missing ROIs and clinical eligibility, including the nearest assessment within 28 days and pending cases.

## Direct ADNI evidence

### Blujus et al. (2026)

[The Impact of Denoising Approaches on the Relationship Between Alzheimer's Disease Diagnostic Status and Network Topology Measures](https://doi.org/10.1002/hbm.70622) used R ComBat on Fisher-z upper-triangle edges from Power 264 Pearson matrices. ADNI-2/3 groups were GE, Philips and Siemens. The model preserved age, sex, diagnosis, APOE4 and education. Graph analysis used reconstructed symmetric matrices.

- **Sample size** · The [article](https://onlinelibrary.wiley.com/doi/full/10.1002/hbm.70622) reports 34,716 × 156. Clinical counts (60 CN, 55 MCI, 38 AD) and manufacturer counts each total 153.
- **Scanner effects** · FDR-controlled associations fell from about 1–37% of edges to 0%. Philips scans came from ADNI-2 and GE/Siemens from ADNI-3, confounding scanner and phase.

### Other studies

These studies support testing ComBat as a baseline. Method choice depends on the endpoint.

- [Gao et al. (2023)](https://doi.org/10.1016/j.neuroimage.2023.120277) used R neuroCombat for white–gray matter connectivity in ADNI-2/3, BLSA and OASIS-3, preserving age and sex.
- [Zhang et al. (2026)](https://doi.org/10.1002/alz.71891) studied ADNI regional excitation–inhibition ratios, a separate endpoint from FC edges.
- [Yu et al. (2018)](https://doi.org/10.1002/hbm.24241) reported lower site effects and retained age associations across four sites, varying by atlas and metric.
- [Chen et al. (2022)](https://doi.org/10.1016/j.neuroimage.2022.119198) compared FC-ComBat, Block-ComBat and FC-CovBat for community analyses.
- [Wang et al. (2023)](https://doi.org/10.1016/j.neuroimage.2023.120089) compared 11 resting-state methods and reported favorable SMA performance.

## Software and reviewed versions

Python [neuroCombat](https://github.com/Jfortin1/neuroCombat) takes features × scans and categorical and continuous covariates. [Reviewed version](https://github.com/Jfortin1/neuroCombat/blob/ac82a067412078680973ddf72bd634d51deae735/README.md)

| Alternative | Use and constraints |
|---|---|
| [neuroCombat R](https://github.com/Jfortin1/neuroCombat_Rpackage) · [version](https://github.com/Jfortin1/neuroCombat_Rpackage/blob/fbec46a61bc92bedb450b0e44addae4ce6afa934/README.md) | Features × scans and a biological design matrix via `mod`. Used by Gao et al. |
| [neuroHarmonize](https://github.com/rpomponio/neuroHarmonize) · [version](https://github.com/rpomponio/neuroHarmonize/blob/22c550b68e8413f5a64b279afb7e6796185f6a0d/README.md) | Scans × features and `SITE`. Optional GAM and separate `harmonizationLearn` and `harmonizationApply`. Check [holdout constraints](https://github.com/rpomponio/neuroHarmonize#applying-pre-trained-models-to-new-data) and the [structural MRI study](https://doi.org/10.1016/j.neuroimage.2019.116450). |
| [FCHarmony](https://github.com/andy1764/FCHarmony) · [version](https://github.com/andy1764/FCHarmony/blob/a31b96b9d7b993e7a68f846155fbbdde5131cd8e/README.md) | R implementations of `fcComBat`, `blComBat` and `fcCovBat` for network comparisons. See [CovBat](https://github.com/andy1764/CovBat_Harmonization). |
| [longCombat](https://github.com/jcbeer/longCombat) | Repeated observations with participant effects. [Beer et al.](https://doi.org/10.1016/j.neuroimage.2020.117129) used ADNI cortical thickness. Validate separately for FC. |
| [SMA](https://github.com/hzhoustat/PNAS2018) | [Wang’s scripts](https://github.com/Chaogan-Yan/PaperScripts/tree/master/WangYW_2023_NeuroImage) combine MATLAB, R and Python. |

## Proposed support for other atlases

[Independent atlas extraction](../../🔴05-postprocessing-XCP-D/docs/04_06_extract_regional_timeseries.md) ends at regional signals. A future FC adapter would need these checks.

1. Join `timeseries.tsv`, `labels.tsv`, `frames.tsv`, `roi_coverage.tsv` and `artifact.json` by run. Preserve atlas ID, space, atlas and BOLD hashes, profile, eligibility and frame mapping.
2. Define run, visit or participant rows and aggregation. Keep participant IDs for repeated scans and splits.
3. Flag missing, nonfinite or constant signals. Record retained frames and duration. Keep undefined correlations missing. Use 0.5 coverage as a configurable review flag.
4. Fix the Pearson edge map. Preserve raw and Fisher-z values and document ±1 handling. Unique edges · 79,800 for 400 ROIs, 34,716 for 264.
5. Preserve frame gaps for filtering, spectral and lag analyses. Avoid repeated denoising.
6. Proposed outputs · `fc_r`, `fc_z_edges`, `edge_index.tsv`, `observations.tsv`, settings, hashes, missingness and status.

Before reusing FC, match atlas, estimator, ROI order, retained samples and denoising.
