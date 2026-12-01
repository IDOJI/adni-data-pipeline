# 🟥 07 · Connectivity harmonization code

[Run the scanner audit](../README.md#audit-the-scanner-groups)

## 🟩 Code relationships

Both commands check the cohort and model design. Only `fit` calls the ComBat fitting function.

[![07_00 delegates to 07_01, which reads verified FC through 07_02 and checks the design and conditionally fits ComBat through 07_03.](../../../.github/diagrams/07_00_code_harmonization.png)](../../../.github/diagrams/07_00_code_harmonization.png)

[Mermaid source](../../../.github/diagrams/07_00_code_harmonization.mmd)

## 🟩 Scripts

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project

| Origin | Script | Role |
|:---:|---|---|
| 🟡 | [07_00_harmonize.py](07_00_harmonize.py) | Start a scanner-group audit or a ComBat fit from the study’s BIDS path. |
| 🟡 | [07_01_harmonize_cohort.py](fc_harmonization/07_01_harmonize_cohort.py) | Select one eligible scan per participant and write the cohort audit or fitted results. |
| 🟡 | [07_02_connectome.py](fc_harmonization/07_02_connectome.py) | Check ROI labels and coverage, then extract the upper triangle of each 4S256 Pearson FC matrix. |
| 🟡 | [07_03_combat_model.py](fc_harmonization/07_03_combat_model.py) | Fit cross-sectional ComBat across scanners and summarize the adjustment for each edge. |
