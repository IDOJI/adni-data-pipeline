# 🟥 Connectivity harmonization code relationships

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project · Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

## 🟩 Scanner harmonization

Both commands check the cohort and model design. Only `fit` calls the ComBat fitting function.

| Script | Role | Output |
|---|---|---|
| <a id="script-07-00"></a>[07_00](../code/07_00_harmonize.py) | Start a scanner-group audit or a ComBat fit from the study’s BIDS path. | Cohort audit or adjusted FC |
| <a id="script-07-01"></a>[07_01](../code/fc_harmonization/07_01_harmonize_cohort.py) | Select one eligible scan per participant and write the cohort audit or fitted results. | Fit outputs and audit |
| <a id="script-07-02"></a>[07_02](../code/fc_harmonization/07_02_connectome.py) | Check ROI labels and coverage, then extract the upper triangle of each 4S256 Pearson FC matrix. | Aligned edges |
| <a id="script-07-03"></a>[07_03](../code/fc_harmonization/07_03_combat_model.py) | Fit cross-sectional ComBat across scanners and summarize the adjustment for each edge. | Adjusted edges and diagnostics |

[![07_00 delegates to 07_01, which reads verified FC through 07_02 and checks the design and conditionally fits ComBat through 07_03.](../../../.github/diagrams/07_00_code_harmonization.png)](../../../.github/diagrams/07_00_code_harmonization.png)

[Mermaid source](../../../.github/diagrams/07_00_code_harmonization.mmd)

[Code index](../code/README.md) · [Run the scanner audit](../README.md#audit-the-scanner-groups) · [Script inputs and outputs](07_00_harmonize.md)
