# Repository instructions

- Number authored study guides `SS_NN_topic.md` in reading order within each stage. Use `SS_00` for the main guide and `00_NN` for shared guides. Keep numbered guides together in the stage’s `docs/` directory. Keep discovery, attribution and archived source filenames stable.
- Each stage contains `code/`, `docs/` and a `README.md` with a brief description, a runnable command and links to the code and guides. Pass the study folder to every stage. Step 2 converts DICOMs to participant folders. Step 3 builds and verifies BIDS. Put scripts, settings and dependencies in `code/`. Group scripts by task. Credit upstream code in the README and list script roles in the stage guide.
- Keep the original import hashes and commit history under `support/config/` when editing the integrated protocol.
- Maintain each method in its numbered study directory. Shared utilities live in `support/`. Use the numbered files directly. Setup, imports, tests and study commands must work without creating compatibility directories or links. Do not make a historical Research Selection Table a required input or the authoritative selection source.
- Update execution order and each stage's input/output/validation contract in the pipeline index and the numbered stage guide.
- Keep data, raw clinical tables, real participant lists, private configuration, execution results and license files outside the repository. Use synthetic examples only.
- Review original-repository updates on a test branch with local code, provenance, docs and tests. Installation must not automatically follow the original remote branch.
- Distinguish command plans from completed execution, and technical validation from research inclusion decisions. Full MRIQC/fMRIPrep execution requires a separate request and verification of the actual environment.
- Validation: `python -m pytest -q` and `python support/workflow/00_03_inspect_pipeline.py doctor` from a clean checkout. Preserve live deployment-bound files, work/cache identities and data. Use the primary checkout for routine work and final validation. If a live job requires temporary isolation, integrate the verified changes into the primary checkout and remove the temporary worktree after checking it for unique files.

- Explicit user authorization on 2026-11-06 permits the two unchanged CC0 OpenNeuro ds000030 1.0.0 NIfTI payloads and their public metadata/provenance under `RS-fMRI/support/reproducibility/public_data/ds000030-1.0.0/`, exactly as listed in `public_dataset.json`. This narrow public-example exception does not permit private ADNI images, clinical data, unrelated participant lists or software license keys.

- Write all repository-owned Markdown explanations, headings, tables and example comments in English. Retain original protocol copyright, GPL and citation files; identify owned-source modifications. Separately pinned SNP/atlas sources require a reviewed update.
