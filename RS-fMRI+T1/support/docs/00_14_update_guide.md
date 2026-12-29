# Update the pipeline

## Inactive checkout

```sh
git pull --ff-only
cd RS-fMRI+T1
python support/workflow/00_03_inspect_pipeline.py doctor
python -m pytest -q
```

Each study stage keeps its implementation in `code/` and its guides in `docs/`. Review optional atlas changes through the [atlas guide](../../🔴05-postprocessing-XCP-D/docs/04_03_choose_atlas.md).

## Active batches

For active batches, retain the frozen source/configuration and validate a separate checkout first. Source relocation must preserve scientific settings and cache identity at an idle handoff; see the [live-installation contract](00_12_source_integration.md#existing-live-installations).

## Stage changes

To modify a stage, edit its code, update the corresponding numbered guide and run the relevant tests. Port later changes from the original project through a reviewed branch while preserving attribution; do not automatically follow its remote branch.
