# Repository instructions

- Introduce installation and shared prerequisites once in Step 0. Keep one active modality root with a single index of Steps 0–8 and a final references section. Retired tools and their documentation belong in `legacy/` pending disposal.
- Keep Step 4A and Step 4B under one preprocessing directory. Follow the [stage README format](docs/00_13_pipeline_guide.md#stage-readme) from Step 0 onward. Place Guides, Code and diagram source links only under a final level-one `# 🟥 References` heading after Next. Keep the default route on the page and group detailed guides by task in `docs/README.md`. Use the study folder and previous verified outputs. Stop for ambiguous or inconsistent evidence.
- Keep executable entry points numbered. Prefix internal Python modules with `_`, including numbered helpers. Import the real files. Never recreate aliases or generate compatibility paths.
- Keep the script index and role descriptions in `code/README.md`. Use headings and local anchors for detailed roles. Keep study guides in `docs/` and avoid duplicate inventories. Number guides `SS_NN_topic.md` and shared references `00_NN_topic.md`.
- In Step 1, explain how the input CSV files determine selection and show the downloaded DICOM tree. Pair the Mermaid source with a white-background PNG. Identify original and adapted work at its actual scope.
- Keep the original import hashes and commit history under `support/config/` when editing the integrated protocol.
- Maintain each method in its numbered study directory. Shared utilities live in `support/`. Use the numbered files directly. Setup, imports, tests and study commands must work without creating compatibility directories or links. Do not make a historical Research Selection Table a required input or the authoritative selection source.
- Keep the pipeline index and stage input, output and validation contracts consistent.
- Keep data, raw clinical tables, real participant lists, private configuration, execution results and license files outside the repository. Use synthetic examples only.
- Review original-repository updates on a test branch with local code, provenance, docs and tests. Installation must not automatically follow the original remote branch.
- Distinguish command plans from completed execution, and technical validation from research inclusion decisions. Full MRIQC/fMRIPrep execution requires a separate request and verification of the actual environment.
- Validation: `python -m pytest -q` and `python support/workflow/00_03_inspect_pipeline.py doctor` from a clean checkout. Preserve live deployment-bound files, work/cache identities and data. Use the primary checkout for routine work and final validation. If a live job requires temporary isolation, integrate the verified changes into the primary checkout and remove the temporary worktree after checking it for unique files.

- Explicit user authorization on 2026-11-06 permits the two unchanged CC0 OpenNeuro ds000030 1.0.0 NIfTI payloads and their public metadata/provenance under `RS-fMRI+T1/support/reproducibility/public_data/ds000030-1.0.0/`, exactly as listed in `public_dataset.json`. This narrow public-example exception does not permit private ADNI images, clinical data, unrelated participant lists or software license keys.

- Write all repository-owned Markdown explanations, headings, tables and example comments in English. Retain original protocol copyright, GPL and citation files; identify owned-source modifications. Separately pinned SNP/atlas sources require a reviewed update.
