# 07 · Harmonize connectivity across scanners with ComBat

[Run this stage](../README.md)

Supply the final imaging and clinical decisions from stage 06 and `review/scanners.tsv`. The audit selects one scan per person and requires at least five participants in each of two or more scanner groups. Read original and adjusted measurements in `$ADNI_WORK_DIR/04-harmonization/fit/fc.npz`. [Scanner table and model](07_01_fit_fc_harmonization.md)

## Scripts

<!-- scripts -->
| Order | Code | Task | Input | Output |
|---|---|---|---|---|
| 07.00 | <a id="script-07-00"></a>[07_00_harmonize.py](../code/07_00_harmonize.py) | Start a scanner-group audit or a ComBat fit from the study’s BIDS path. | Final inclusion and scanner map | Cohort audit or adjusted FC |
| 07.01 | <a id="script-07-01"></a>[07_01_harmonize_cohort.py](../code/fc_harmonization/07_01_harmonize_cohort.py) | Select one eligible scan per participant and write the cohort audit or fitted results. | Verified FC and covariates | Fit outputs and audit |
| 07.02 | <a id="script-07-02"></a>[07_02_connectome.py](../code/fc_harmonization/07_02_connectome.py) | Check ROI labels and coverage, then extract the upper triangle of each 4S256 Pearson FC matrix. | FC matrices and atlas labels | Aligned edges |
| 07.03 | <a id="script-07-03"></a>[07_03_combat_model.py](../code/fc_harmonization/07_03_combat_model.py) | Fit cross-sectional ComBat across scanners and summarize the adjustment for each edge. | Edges, scanner and covariates | Adjusted edges and diagnostics |
<!-- /scripts -->

## 🟩 Code relationships

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project · Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

### 🟨 Scanner harmonization

Both commands check the cohort and model design. Only `fit` calls the ComBat fitting function.

[![07_00 delegates to 07_01, which reads verified FC through 07_02 and checks the design and conditionally fits ComBat through 07_03.](../../../.github/diagrams/07_00_code_harmonization.png)](../../../.github/diagrams/07_00_code_harmonization.png)

[Mermaid source](../../../.github/diagrams/07_00_code_harmonization.mmd)

[All stage guides](./)
