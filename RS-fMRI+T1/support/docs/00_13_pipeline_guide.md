# Adding or updating a stage

1. Keep one [index of Steps 0–8](../../README.md#steps-and-commands). Put installation and tool checks in Step 0.
2. Keep a numbered command in `code/`. Prefix internal Python modules with `_` and import the source files directly. List each script once in `code/README.md` and link its role to a local heading.
3. Give the stage README six sections in order — Purpose, Required inputs, Run, Expected outputs, Verify and Next step. Keep `#input`, `#run` and `#results` anchors. Use the study folder as the first argument and pick up the previous verified output. The next-step link should name only the step number.
4. Put optional details in `docs/`. In Step 1, keep a short diagram of the CSV filters and an example DICOM tree. Update both Mermaid and the white-background PNG.
5. Move retired tools and guides to `legacy/`. Keep private configuration and results outside the checkout. Preserve evidence, licensing, attribution and QC rules.

## Validation

New local imaging examples use the seeded entry points. Keep the distinct 7.A aCompCor and S10 36P/GSR profiles explicit. Do not present planned features as runnable commands.

After a code change, run `python -m pytest -q` and `python support/workflow/00_03_inspect_pipeline.py doctor` from `RS-fMRI+T1/`. Use a separate checkout for changes while an existing deployment is running.
