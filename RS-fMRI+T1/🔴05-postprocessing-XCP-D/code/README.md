# 🟥 Step 5 · Scripts

## 🟩 Default

Start here to process the participants whose Step 4B outputs are ready for XCP-D.

| Script | Description |
|---|---|
| [04_00_postprocess.py](04_00_postprocess.py) | Run XCP-D on verified fMRIPrep derivatives. |

## 🟩 Optional XCP-D commands

Use these tools when you manage XCP-D runs manually or need to free up local storage after processing.

| Script | Description |
|---|---|
| [04_01_seeded_xcpd.py](optional/xcpd_integrated_qc/04_01_seeded_xcpd.py) | Apply the fixed-seed XCP-D profile. |
| [04_06_offload_completed.py](optional/xcpd_integrated_qc/04_06_offload_completed.py) | Verify and move completed pairs to external storage. |

## 🟩 Optional atlas commands

Use these tools to extract regional time series with an atlas other than the default 4S256 or to investigate low parcel coverage.

| Script | Description |
|---|---|
| [04_07_atlas_sources.py](optional/atlas_bold/04_07_atlas_sources.py) | Install pinned atlas sources and verify their files. |
| [04_08_atlas_catalog.py](optional/atlas_bold/04_08_atlas_catalog.py) | List installed atlases and parcel labels. |
| [04_09_atlas_inputs.py](optional/atlas_bold/04_09_atlas_inputs.py) | Link BIDS runs to image IDs and map retained frames to acquisition times. |
| [04_11_extract_atlas_signals.py](optional/atlas_bold/04_11_extract_atlas_signals.py) | Extract parcel BOLD time series and coverage. |
| [04_12_diagnose_coverage.py](optional/atlas_bold/04_12_diagnose_coverage.py) | Compare parcel coverage with EPI and anatomical masks. |

## 🟩 Configuration

Consult these files to check which XCP-D settings and atlas versions the pipeline uses.

| File | Description |
|---|---|
| [xcpd_linc.seeded.example.json](config/xcpd_linc.seeded.example.json) | Fixed-seed XCP-D profile. |
| [xcpd_linc.example.json](config/xcpd_linc.example.json) | Standalone XCP-D configuration template. |
| [catalog.json](atlas_bold/catalog.json) | List atlas spaces, parcels and expected labels. |
| [sources.lock.json](atlas_bold/sources.lock.json) | Pin the source revision for each atlas library. |
| [templateflow_payloads.json](atlas_bold/templateflow_payloads.json) | Verify checksums for cached TemplateFlow files. |

[Internal files](internal/README.md) · [Guides](../docs/README.md) · [Slurm script](slurm/04_04_slurm_task.py)
