# TemplateFlow atlas cache

From `RS-fMRI+T1/`, install the pinned TemplateFlow archive and its two template datasets, then fetch the public 2 mm label images.

```sh
source_tool=🔴05-postprocessing-XCP-D/code/optional/atlas_bold/04_07_atlas_sources.py
python "$source_tool" install --source templateflow &&
python "$source_tool" fetch-templateflow &&
python "$source_tool" status --source templateflow
```

## Verify the cache

Check that `verified_sha256_files` equals `expected_files` and the source reports `pinned_clean`. The fetcher verifies byte size, annex digest and SHA-256 against [templateflow_payloads.json](../code/atlas_bold/templateflow_payloads.json), which records filenames and dataset pins. Git-annex or LFS pointers cannot serve as label images.

TemplateFlow payloads live in the ignored `code/atlas_bold/02_atlases/` cache. Neuroparc and CBIG images remain in their [source submodules](04_03_choose_atlas.md). Keep ADNI images, time series and extraction outputs outside the repository.
