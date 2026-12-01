# 🟥 07 · Connectivity harmonization code

[Run the scanner audit](../README.md#audit-the-scanner-groups)

## 🟩 Scripts

| Script | Role |
|---|---|
| [07_00_harmonize.py](07_00_harmonize.py) | Start a scanner-group audit or a ComBat fit from the study’s BIDS path. |
| [07_01_harmonize_cohort.py](fc_harmonization/07_01_harmonize_cohort.py) | Select one eligible scan per participant and write the cohort audit or fitted results. |
| [07_02_connectome.py](fc_harmonization/07_02_connectome.py) | Check ROI labels and coverage, then extract the upper triangle of each 4S256 Pearson FC matrix. |
| [07_03_combat_model.py](fc_harmonization/07_03_combat_model.py) | Fit cross-sectional ComBat across scanners and summarize the adjustment for each edge. |
