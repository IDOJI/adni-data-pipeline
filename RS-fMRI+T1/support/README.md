# 🟥 RS-fMRI support

## 🟩 Set up or run a study

| Need | Open |
|---|---|
| Install the tools or check host requirements | [Installation](../🔴00-installation/README.md) · [Platform notes](docs/00_02_platform_execution.md) |
| Set input paths or locate an output | [Study setup](../🔴00-installation/README.md#run) · [Study folder by stage](docs/00_18_study_folder_by_stage.md) |
| Try the workflow without ADNI data | [Synthetic scan pairing](reproducibility/00_07_run_examples.md#offline-image-id-pairing-example) · [Public imaging example](reproducibility/00_07_run_examples.md#real-public-image-example) |
| Choose what to run next | [Eight study steps](../README.md#steps-and-commands) · [Review holds and errors](docs/00_18_study_folder_by_stage.md#error-workbook) |
| Evaluate the choice of anatomical reference | [Pairing study design and commands](docs/00_19_pairing_study.md) |
| Build Step 3 BIDS in a browser | [Step 3 GUI](gui/README.md) |
| Run or recover a managed batch | [Batch tools](workflow/) · [Troubleshooting](pipeline/00_11_troubleshooting.md) |

## 🟩 Methods and maintenance

| Folder | Contents |
|---|---|
| [`docs/`](docs/) | Methods, validation and maintenance guides |
| [`config/`](config/) | Settings templates, version pins and source records |
| [`workflow/`](workflow/) | Batch orchestration, resource checks, recovery and the pairing study |
| [`tests/`](tests/) | Software tests and fixtures |
| [`pipeline/`](pipeline/README.md) | Shared processing utilities |
| [`provenance/`](provenance/) | Source history and archived references |

[Protocol methods](docs/00_01_protocol_index.md) · [Shared script index](00_05_scripts.md) · [Pinned versions](config/00_06_versions.md) · [Update an existing checkout](docs/00_14_update_guide.md)
