# 07 · Harmonize connectivity across scanners with ComBat

[Run this stage](../README.md)

Supply the final imaging and clinical decisions from Step 7 and `review/scanners.tsv`. The audit selects one scan per person and requires at least five participants in each of two or more scanner groups. Read original and adjusted measurements in `$ADNI_WORK_DIR/04-harmonization/fit/fc.npz`. [Scanner table and model](07_01_fit_fc_harmonization.md)

[Script roles, inputs and outputs](../code/README.md)

## 🟩 Code relationships

Yellow nodes show project scripts. Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

### 🟨 Scanner harmonization

Both commands check the cohort and model design. Only `fit` calls the ComBat fitting function.

[![07_00 delegates to 07_01, which reads verified FC through 07_02 and checks the design and conditionally fits ComBat through 07_03.](../../../.github/diagrams/07_00_code_harmonization.png)](../../../.github/diagrams/07_00_code_harmonization.png)

[Mermaid source](../../../.github/diagrams/07_00_code_harmonization.mmd)

[All stage guides](./)
