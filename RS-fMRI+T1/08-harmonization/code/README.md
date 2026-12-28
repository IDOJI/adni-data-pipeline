# Step 8 · Scripts

| Origin<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [07_00_harmonize.py](07_00_harmonize.py) | **Default** · entry point | [Start a scanner-group audit or a ComBat fit from the study’s BIDS path.](#script-07-00) |
| 🟡 | [_07_01_harmonize_cohort.py](fc_harmonization/_07_01_harmonize_cohort.py) | **Default** | [Select one eligible scan per participant and write the cohort audit or fitted results.](#script-07-01) |
| 🟡 | [_07_02_connectome.py](fc_harmonization/_07_02_connectome.py) | **Default** | [Check ROI labels and coverage, then extract the upper triangle of each 4S256 Pearson FC matrix.](#script-07-02) |
| 🟡 | [_07_03_combat_model.py](fc_harmonization/_07_03_combat_model.py) | **Default** | [Fit cross-sectional ComBat across scanners and summarize the adjustment for each edge.](#script-07-03) |

| Settings and dependencies | Use | Role |
|---|---|---|
| [requirements.txt](fc_harmonization/requirements.txt) | **Default** | ComBat dependencies. |
| [fc_harmonization.example.json](fc_harmonization.example.json) | As needed | Standalone harmonization with a private configuration. |

<a id="script-07-00"></a>

## [07_00_harmonize.py](07_00_harmonize.py)

Final inclusion and scanner map → Cohort audit or adjusted FC.

<a id="script-07-01"></a>

## [_07_01_harmonize_cohort.py](fc_harmonization/_07_01_harmonize_cohort.py)

Verified FC and covariates → Fit outputs and audit.

<a id="script-07-02"></a>

## [_07_02_connectome.py](fc_harmonization/_07_02_connectome.py)

FC matrices and atlas labels → Aligned edges.

<a id="script-07-03"></a>

## [_07_03_combat_model.py](fc_harmonization/_07_03_combat_model.py)

Edges, scanner and covariates → Adjusted edges and diagnostics.
