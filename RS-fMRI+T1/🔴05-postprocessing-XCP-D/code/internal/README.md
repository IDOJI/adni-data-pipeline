# 🟥 Step 5 · Internal files

## 🟩 XCP-D execution and quality control

| Script | Description |
|---|---|
| [_04_17_postprocessing.py](xcpd_integrated_qc/_04_17_postprocessing.py) | Verify the preprocessing receipt, schedule XCP-D and publish completed runs. |
| [_04_02_run_xcpd.py](xcpd_integrated_qc/_04_02_run_xcpd.py) | Check eligibility, run XCP-D and validate its outputs. |
| [_04_03_container_entry.py](xcpd_integrated_qc/_04_03_container_entry.py) | Check the input query inside the container before starting XCP-D. |
| [_04_05_qc_report.py](xcpd_integrated_qc/_04_05_qc_report.py) | Write HTML and JSON reports of each pair’s run-level QC. |

## 🟩 Atlas extraction

| Script | Description |
|---|---|
| [_04_10_atlas_contracts.py](atlas_bold/_04_10_atlas_contracts.py) | Read BIDS entities, compare image grids and validate repetition time. |

[Script index](../README.md)
