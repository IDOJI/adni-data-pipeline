# Adding or updating a stage

1. Place numbered scripts and example configurations in the stage’s `code/` folder. Keep modules that share imports or an execution profile together.
2. Put numbered guides in `docs/`. Start `SS_00` with the input, command and expected output. Include each script’s role in the stage inventory.
3. Keep the stage `README.md` to one sentence and links to the code folder and main guide. Update the [study stage table](../../README.md#steps-and-commands).
4. Preserve input, output and QC contracts. Keep private configurations and study results outside Git.

New local imaging examples use the seeded entry points. Keep the distinct 7.A aCompCor and S10 36P/GSR profiles explicit. Do not present planned features as runnable commands.

After a code change, run `python -m pytest -q` and `python support/workflow/00_03_inspect_pipeline.py doctor` from `RS-fMRI/`. Use a separate checkout for changes while an existing deployment is running.
