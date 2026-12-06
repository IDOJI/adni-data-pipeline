# Adding or updating a stage

1. Place numbered scripts and example configurations in the stage’s `code/` folder. Keep modules that share imports or an execution profile together.
2. Put numbered guides in `docs/`. Use `SS_00` for the script inventory or a link to the stage README and script reference.
3. Open the stage `README.md` with its purpose and a command using `"$ADNI_WORK_DIR"` for stage 01 or `"$BIDS"` for stages 02–07. Use visible Input, Run and Results sections with the anchors `#input`, `#run` and `#results`. Link the code folder and numbered guides. Put detailed trees and diagrams in the guides. Update the [study stage table](../../README.md#steps-and-commands).
4. Preserve input, output and QC contracts. Keep private configurations and study results outside Git.

## Validation

New local imaging examples use the seeded entry points. Keep the distinct 7.A aCompCor and S10 36P/GSR profiles explicit. Do not present planned features as runnable commands.

After a code change, run `python -m pytest -q` and `python support/workflow/00_03_inspect_pipeline.py doctor` from `RS-fMRI/`. Use a separate checkout for changes while an existing deployment is running.
