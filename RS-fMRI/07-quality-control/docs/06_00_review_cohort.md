# 06 · Review scan quality and clinical eligibility

[Run this stage](../README.md)

Review MRIQC flags, masks, alignment and surfaces across the cohort. Record each visual decision with its reviewer and date. Supply `DXSUM.csv`, `PTDEMOG.csv` and the reviewed `review/confirmed-st-absence.csv` for clinical eligibility. Open the final imaging master and `03-imaging/inclusion/inclusion_audit.tsv`. [Clinical inclusion](06_05_audit_eligibility.md) · [Step 8 · Harmonize connectivity across scanners with ComBat](../../08-harmonization/README.md)

## Scripts

<!-- scripts -->
| Order | Code | Task | Input | Output |
|---|---|---|---|---|
| 06.00 | <a id="script-06-00"></a>[06_00_review_cohort.py](../code/06_00_review_cohort.py) | Run cohort MRIQC flagging, final imaging review or clinical eligibility checks. | Cohort derivatives and reviews | QC and inclusion records |
| 06.01 | <a id="script-06-01"></a>[06_01_motion_duration.py](../code/06_01_motion_duration.py) | Calculate usable scan duration and frame masks from motion confounds. | Confounds and repetition time | Retained duration and frame masks |
| 06.02 | <a id="script-06-02"></a>[06_02_summarize_motion_from_confounds.py](../code/06_02_summarize_motion_from_confounds.py) | Summarize framewise displacement for each fMRIPrep run. | Confounds table | Motion metrics |
| 06.03 | <a id="script-06-03"></a>[06_03_extract_euler_from_freesurfer.py](../code/06_03_extract_euler_from_freesurfer.py) | Extract a FreeSurfer Euler number for each hemisphere. | Surface reconstruction logs | Hemisphere Euler values |
| 06.04 | <a id="script-06-04"></a>[06_04_finalize_inclusion.py](../code/06_04_finalize_inclusion.py) | Combine motion, Euler numbers and MRIQC flags into session inclusion decisions. | Motion, surfaces and QC | Imaging decisions |
| 06.05 | <a id="script-06-05"></a>[06_05_build_imaging_input.py](../code/06_05_build_imaging_input.py) | Add participant IDs, scan dates and nearest diagnoses to included sessions. | Imaging and clinical sources | Linked visit table |
| 06.06 | <a id="script-06-06"></a>[06_06_validate_clinical.py](../code/06_06_validate_clinical.py) | Match included scans to clinical assessments by participant and date. | Scan dates and assessments | Clinical eligibility |
| 06.07 | <a id="script-06-07"></a>[06_07_validate_inclusion.py](../code/06_07_validate_inclusion.py) | Audit eligibility using source QC, clinical matches and confirmed exclusions. | Clinical and imaging evidence | Inclusion audit |
| 06.08 | <a id="script-06-08"></a>[06_08_collect_sample_sizes.py](../code/06_08_collect_sample_sizes.py) | Count participants and sessions retained at each pipeline stage. | Stage records | Stage counts |
| 06.09 | <a id="script-06-09"></a>[06_09_make_sample_size_table.py](../code/06_09_make_sample_size_table.py) | Tabulate participants and sessions retained or dropped at each stage. | Sample-size manifest | Sample-size table |
| 06.10 | <a id="script-06-10"></a>[06_10_plot_clinical_visits.py](../code/06_10_plot_clinical_visits.py) | Plot imaging dates and matched clinical visits on participant timelines. | Clinical and scan dates | Participant timelines |
<!-- /scripts -->

## 🟩 Code relationships

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project · Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

### 🟨 Cohort review commands

The entry point dispatches one action. Finalization uses the cohort IQM flags and visual review. Clinical assessment reads the finalized cohort.

[![The cohort review entry dispatches iqms, finalize or clinical. The clinical validators exchange the matched visit table.](../../../.github/diagrams/06_00_code_commands.png)](../../../.github/diagrams/06_00_code_commands.png)

[Mermaid source](../../../.github/diagrams/06_00_code_commands.mmd) · [Dispatcher](../../04-preprocessing/code/sessionwise_preprocessing/03_01_imaging.py) · [Shared coordinator](../../support/start/support/imaging.py)

### 🟨 Standalone QC and reporting tools

The XCP-D backend also uses functions from 06_02 and 06_03 to measure motion and Euler numbers.

[![Motion and Euler summaries feed standalone inclusion decisions. Included sessions feed clinical timelines and stage counts. A separate utility checks usable duration.](../../../.github/diagrams/06_00_code_utilities.png)](../../../.github/diagrams/06_00_code_utilities.png)

[Mermaid source](../../../.github/diagrams/06_00_code_utilities.mmd)

[All stage guides](./)
