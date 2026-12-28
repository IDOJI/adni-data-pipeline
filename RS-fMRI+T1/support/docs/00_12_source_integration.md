# Source and attribution

Each [study stage](../../README.md) contains its own code. The [pipeline README](../pipeline/README.md) credits the original protocol.

Original [GPL license](../pipeline/LICENSE), [citation](../pipeline/CITATION.cff) and [NOTICE](../NOTICE.md) are retained.

| Record | Contents |
|---|---|
| [upstream.lock.json](../config/upstream.lock.json) | Original URL and import commit |
| [protocol_sources.json](../config/protocol_sources.json) | Original 76-file import hashes |
| [protocol_files.json](../config/protocol_files.json) | Current file paths and source names for attribution and integrity checks |
| [protocol_history.json](../config/protocol_history.json) | Index of 153 original commits |
| [provenance/](../provenance/README.md) | Historical references and original README |

Private original outputs/full Git history are preserved in local backups, outside the public repository. SNP and optional atlas libraries remain separately pinned.

From `RS-fMRI+T1/`, run `python support/workflow/00_03_inspect_pipeline.py doctor` to check tracked files, attribution and source identity. The source map records provenance. Python imports the files directly. Preserve the original import hashes when editing the code.

## Existing live installations

Keep active batches on their frozen revision, configuration and caches. Before relocating their source, verify an idle handoff and record the new executable binding separately from the analysis identity. Use a new runtime for new seed-1123 analyses. See [updates](00_14_update_guide.md).
