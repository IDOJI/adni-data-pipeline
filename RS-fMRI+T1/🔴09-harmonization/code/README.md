# 🟥 Step 9 · Scripts

## 🟩 Default

Start here after Step 8 when you plan to compare connectivity across scanners.

| Script | Description |
|---|---|
| [07_00_harmonize.py](07_00_harmonize.py) | Run `audit` to check scanner groups against Step 7 decisions, the Step 8 export and `scanners.tsv`, then review the design before `fit`. |

## 🟩 Cohort and connectivity checks

Review these checks when the audit excludes a participant or flags an unexpected connectivity matrix.

| Script | Description |
|---|---|
| [_07_01_harmonize_cohort.py](fc_harmonization/_07_01_harmonize_cohort.py) | Select one eligible scan per participant and record the design, exclusions and model outputs. |
| [_07_02_connectome.py](fc_harmonization/_07_02_connectome.py) | Verify archived 4S256 Pearson matrices, region labels and coverage before extracting the upper triangle. |

## 🟩 ComBat model

Step 9 uses this module during `fit` after you have reviewed the scanner groups and covariates.

| Script | Description |
|---|---|
| [_07_03_combat_model.py](fc_harmonization/_07_03_combat_model.py) | Fit cross-sectional ComBat and summarize changes in scanner effects and biological associations for each connection. |

## 🟩 Configuration

Consult these files when installing ComBat dependencies or setting up a standalone run.

| File | Description |
|---|---|
| [requirements.txt](fc_harmonization/requirements.txt) | List the Python dependencies for ComBat. |
| [fc_harmonization.example.json](fc_harmonization.example.json) | Provide a template for a private harmonization configuration. |

[Guides](../docs/README.md)
