# Add or update a stage

Keep one [index of Steps 0–8](../../README.md#steps-and-commands). Put installation and shared prerequisites in Step 0.

## Stage README

Use one title, short links to `docs/` and `code/`, and these five headings in order.

1. **Purpose** — Describe the operation and result in one sentence.
2. **Input** — List the required paths or prerequisites.
3. **Run** — Give one copyable default sequence. Separate commands that require human review and place irreversible warnings before the command.
4. **Output** — Identify the result, its location and a concrete success check.
5. **Next** — Link only the next step number. Return to the overview after Step 8.

Keep the CSV selection diagram and an example DICOM tree in Step 1. Update both the Mermaid source and the white-background PNG when changing a diagram.

## Guides and scripts

- Group the links in `docs/README.md` by task. Give each option, recovery procedure or method one home. Keep attribution with the material it covers.
- List each script once in `code/README.md` and link the role to a local heading. Use numbered entry points and import underscore-prefixed helpers directly.
- Pass the study folder as the first argument and use the previous verified output. Move retired tools and guides to `legacy/`. Keep private data and settings outside the checkout.

## Validation

Preserve QC rules, evidence, licensing and attribution. Keep the volume-only aCompCor and sessionwise 36P/GSR profiles distinct. Use the seeded entry points for local imaging examples.

After a code change, run `python -m pytest -q` and `python support/workflow/00_03_inspect_pipeline.py doctor` from `RS-fMRI+T1/`. Use a separate checkout while an existing deployment is running.
