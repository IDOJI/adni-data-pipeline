# Trace the scanner audit and model fit

[Run Step 9](../README.md#run) · [Scripts](../code/)

## Compare the two commands

Both `audit` and `fit` verify the selected cohort, scan identity and model design. Only `fit` estimates the ComBat adjustment. [Prepare the scanner table and interpret the model](07_01_fit_fc_harmonization.md)

[![07_00 delegates to 07_01, which reads verified FC through 07_02 and checks the design and conditionally fits ComBat through 07_03.](../../../.github/diagrams/07_00_code_harmonization.png)](../../../.github/diagrams/07_00_code_harmonization.png)

[Mermaid source](../../../.github/diagrams/07_00_code_harmonization.mmd)
