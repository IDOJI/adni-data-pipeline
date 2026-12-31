# Add or update a stage

Keep one [index of Steps 0–9](../../README.md#steps-and-commands). Put installation and shared prerequisites in Step 0.

## Stage README

Step 4 links to two parts. Use the stage format for each part and link Step 4A to Step 4B.

Use `# 🟥 ` for the page title and References, `## 🟩 ` for sections and `### 🟨 ` for subsections. Separate each square from its heading with a thin space (U+2009). Keep the `run` and `output` anchors so links from other guides stay valid.

For Steps 1–9, start with the stage title followed by these five level-two headings in order.

1. **Purpose** — Describe the operation and result in one sentence.
2. **Input** — List the required paths or prerequisites.
3. **Run 💝** — Give one copyable default sequence. Separate commands that require human review and place irreversible warnings before the command.
4. **Output** — Identify the result, its location and a concrete success check.
5. **Next** — Link only the next step number. Return to the overview after Step 9.

Start the Step 0 README with `# 🟥 Set up the environment`. Link `🟩 Step 0 · Set up the environment` to `docs/00_01_environment.md` and nest the optional manual setup guide under it. Keep the shared setup command, its inputs and outputs in the environment guide and link back to `#installation` for Steps 1–9.

Under `# 🟥 Installation`, list Steps 1–9. Link each step number and task name together to its stage README, as in `🟩 Step 1 · Selection`. Nest each installation guide in a separate bullet under its step. Nest `🟨 Step 4A · Preparation` and `🟨 Step 4B · MRIQC and fMRIPrep` under `🟩 Step 4 · fMRIPrep preprocessing`, each with its own README link and guides. Use `stepN_tool.md` for these guides.

After **Next**, finish with the level-one heading `# 🟥 References`. On one line, link **Guides** to `#installation` in Step 0 and to `docs/` in Steps 1–9. Add the **Code** link to `code/` after ` · `. In Step 1, append the Mermaid source link to the same line.

Keep the CSV selection diagram and an example DICOM tree in Step 1. Update both the Mermaid source and the white-background PNG when changing a diagram.

## Guides and scripts

- List each guide once in the Step 0 README under **Set up the environment** or **Installation**. For Steps 1–9, group links by task in `docs/README.md`. Give each option, recovery procedure or method one home. Keep attribution with the material it covers.
- Group scripts by task in `code/README.md`. Start with **Default**. Under each heading, give one sentence on when to use the tools, then link each filename once in a **Script** and **Description** table. Use **File** and **Description** for configuration. If a stage has a `code/internal/` index, list its helpers there and link to it. Keep attribution with the relevant descriptions.
- Set `REPO`, `ADNI_WORK_DIR` and `STEP_NAME` in the first Run block. Step 3 takes the two full paths directly. Other steps use `BASE_DIR` to construct them. Pass the study and its chosen output directory to the command. Read prior outputs from verified records. Keep each review or cleanup decision separate. Move retired tools and guides to `legacy/`. Keep private data and settings outside the checkout.

## Validation

Preserve QC rules, evidence, licensing and attribution. Keep the volume-only aCompCor and sessionwise 36P/GSR profiles distinct.

After a code change, run `python -m pytest -q` and `python support/workflow/00_03_inspect_pipeline.py doctor` from `RS-fMRI+T1/`. Use a separate checkout while an existing deployment is running.
