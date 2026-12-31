# 🟥 Step 9 · Scripts

| Origin<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [07_00_harmonize.py](07_00_harmonize.py) | **Default** · entry point | [Audit scanner groups or fit ComBat from the study folder.](#script-07-00) |
| 🟡 | [_07_01_harmonize_cohort.py](fc_harmonization/_07_01_harmonize_cohort.py) | **Default** | [Select one eligible scan per participant and write the cohort audit or fitted results.](#script-07-01) |
| 🟡 | [_07_02_connectome.py](fc_harmonization/_07_02_connectome.py) | **Default** | [Check ROI labels and coverage, then extract the upper triangle of each 4S256 Pearson FC matrix.](#script-07-02) |
| 🟡 | [_07_03_combat_model.py](fc_harmonization/_07_03_combat_model.py) | **Default** | [Fit cross-sectional ComBat across scanners and summarize the adjustment for each edge.](#script-07-03) |

| Settings and dependencies | Use | Role |
|---|---|---|
| [requirements.txt](fc_harmonization/requirements.txt) | **Default** | ComBat dependencies. |
| [fc_harmonization.example.json](fc_harmonization.example.json) | As needed | Standalone harmonization with a private configuration. |

<a id="script-07-00"></a>

## 🟩 [07_00_harmonize.py](07_00_harmonize.py)

Start here after Step 8 when you plan to compare connectivity across scanners.

Use `--export-dir` to check the Step 8 export for the selected QC configuration. Read the Step 7 decisions and `Step01_selection/1.clinical-data/scanners.tsv`. Use `audit` to check the design before running `fit`.

<a id="script-07-01"></a>

## 🟩 [_07_01_harmonize_cohort.py](fc_harmonization/_07_01_harmonize_cohort.py)

Review these selection rules when a participant has several eligible visits or is missing from the audit.

Verified FC and covariates → Fit outputs and audit.

<a id="script-07-02"></a>

## 🟩 [_07_02_connectome.py](fc_harmonization/_07_02_connectome.py)

Check this helper when the audit flags inconsistent region labels or insufficient atlas coverage.

Verify the joint review and original run records for merged cohorts. Read each archived FC matrix and coverage table to extract aligned edges.

<a id="script-07-03"></a>

## 🟩 [_07_03_combat_model.py](fc_harmonization/_07_03_combat_model.py)

Step 9 uses this module during `fit` after you have reviewed the scanner groups and covariates.

Edges, scanner and covariates → Adjusted edges and diagnostics.
