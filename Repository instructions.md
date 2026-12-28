# Repository instructions

- This public source repository organizes ADNI pipelines by modality under `RS-fMRI+T1/` and `SNP/`. Read each module's implementation status before describing it as validated.
- Read the relevant modality's `Repository instructions.md` and README before working. The RS-fMRI protocol is ordinary owned source; review its changes in this repository. SNP/atlas submodules remain separately pinned.
- Do not commit original images, clinical tables, genetic data, real participant IDs, private configuration, execution results, license keys or credentials. Use synthetic examples only.
- Do not introduce a Selection Table-centered workflow. Maintain RS-fMRI implementation and guides in `RS-fMRI+T1/`, with installation in Step 0 and the study workflow in Steps 1–8. Each stage exposes `code/`, `docs/` and a short `README.md`. Preserve stage contracts and source attribution. Use numbered commands and import `_`-prefixed internal modules directly. Keep retired material in `legacy/`. Do not generate old directories or links.
- Review owned RS-fMRI source changes with provenance and compatibility tests. SNP/atlas pins still require explicit review; core installation requires no protocol submodule update.

## Local verification

- After changing code, dependencies or validation settings, Codex runs `python3 tools/verify_local.py` from the repository root on the local machine. Follow the [setup instructions](README.md#local-verification). Stage new source files intended for the commit so the layout checks can see them. Keep private inputs and results outside Git.
- Resolve failures and repeat the checks before publishing changes. Report failures, skips and missing prerequisites accurately. Synthetic checks do not validate a real cohort.
- For a commit-only or push-only request on existing changes, skip builds and tests unless explicitly requested. Keep GitHub Actions disabled. Do not attach validation to Git hooks or require remote check results.

## Codex co-author attribution

- Commits with Codex contributions must include the trailer `Co-authored-by: Codex <codex@openai.com>`.
- `.githooks/commit-msg` adds this trailer in Codex environments, preserves other co-authors and prevents duplicates. Follow the [setup guide](.githooks/README.md).
- In a new clone, check existing hook configuration, then enable it with `git config --local core.hooksPath .githooks`. Set `CODEX_COAUTHOR=1` explicitly in Codex environments without `CODEX_THREAD_ID`.

- Explicit user authorization on 2026-11-06 permits the two unchanged CC0 OpenNeuro ds000030 1.0.0 NIfTI payloads and their public metadata/provenance under `RS-fMRI+T1/support/reproducibility/public_data/ds000030-1.0.0/`, exactly as listed in `public_dataset.json`. This narrow public-example exception does not permit private ADNI images, clinical data, unrelated participant lists or software license keys.

- Write all repository-owned Markdown explanations, headings, tables and example comments in English. Retain original protocol copyright, GPL and citation files; identify owned-source modifications. Separately pinned SNP/atlas sources require a reviewed update.
- When editing a workflow diagram, update its Mermaid source and matching white-background PNG in [.github/diagrams/](.github/diagrams/). Embed the PNG in the guide so GitHub Mobile can display it.
