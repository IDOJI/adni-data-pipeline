# 🟥 Step 4A · Scripts

## 🟩 Default

Start here to check which BOLD–T1w pairs in your Step 3 dataset are ready for preprocessing.

| Script | Description |
|---|---|
| [03_00_prepare.py](03_00_prepare.py) | Verify the scan mappings, prepare corrected sidecars and write the binding receipt for Step 4B. |

## 🟩 Optional visit check

Use this command when your session list identifies visits by `VISCODE` values such as `bl` or `m06`.

| Script | Description |
|---|---|
| [02_19_validate_handoff.py](optional/02_19_validate_handoff.py) | Validate retained BOLD visits, optionally check source QC grades and export MRIQC session lists. |

[Internal files](internal/README.md) · [Guides](../docs/README.md)
