# TemplateFlow atlas cache

From `RS-fMRI+T1/`, install the pinned TemplateFlow archive and its two template datasets, then fetch the public 2 mm label images.

```sh
source_tool=🔴05-postprocessing-XCP-D/code/optional/atlas_bold/04_07_atlas_sources.py
python "$source_tool" install --source templateflow &&
python "$source_tool" fetch-templateflow &&
python "$source_tool" status --source templateflow
```

## Verify the cache

Require `pinned_clean` and `verified_sha256_files` equal to `expected_files`. Check size, annex digest and SHA-256 against [templateflow_payloads.json](../code/atlas_bold/templateflow_payloads.json). Use actual images, not pointers.

TemplateFlow uses the ignored `code/atlas_bold/02_atlases/` cache. Neuroparc and CBIG use [submodules](04_03_choose_atlas.md). Keep private data and outputs outside Git.
