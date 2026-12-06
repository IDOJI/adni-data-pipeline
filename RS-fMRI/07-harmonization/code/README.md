| Origin<br>🟢 statMIND<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [07_00_harmonize.py](07_00_harmonize.py) | **Default** · entry point | [Start a scanner-group audit or a ComBat fit from the study’s BIDS path.](../docs/07_00_harmonize.md#script-07-00) |
| 🟡 | [07_01_harmonize_cohort.py](fc_harmonization/07_01_harmonize_cohort.py) | **Default** | [Select one eligible scan per participant and write the cohort audit or fitted results.](../docs/07_00_harmonize.md#script-07-01) |
| 🟡 | [07_02_connectome.py](fc_harmonization/07_02_connectome.py) | **Default** | [Check ROI labels and coverage, then extract the upper triangle of each 4S256 Pearson FC matrix.](../docs/07_00_harmonize.md#script-07-02) |
| 🟡 | [07_03_combat_model.py](fc_harmonization/07_03_combat_model.py) | **Default** | [Fit cross-sectional ComBat across scanners and summarize the adjustment for each edge.](../docs/07_00_harmonize.md#script-07-03) |

| Settings and dependencies | Use | Role |
|---|---|---|
| [requirements.txt](fc_harmonization/requirements.txt) | **Default** | ComBat dependencies. |
| [fc_harmonization.example.json](fc_harmonization.example.json) | As needed | Standalone harmonization with a private configuration. |
