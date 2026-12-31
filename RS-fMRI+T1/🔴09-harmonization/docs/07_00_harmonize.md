# Trace the scanner audit and model fit

[Run Step 9](../README.md#run) · [Scripts](../code/)

## Compare the two commands

Both commands check cohort, scan identity and design. `fit` also estimates ComBat. [Run options](07_01_fit_fc_harmonization.md#run-options) · [Scanner map](07_01_fit_fc_harmonization.md#prepare-private-inputs)

[![07_00 delegates to 07_01, which reads verified FC through 07_02 and checks the design and conditionally fits ComBat through 07_03.](../../../.github/diagrams/07_00_code_harmonization.png)](../../../.github/diagrams/07_00_code_harmonization.png)

[Mermaid source](../../../.github/diagrams/07_00_code_harmonization.mmd)
