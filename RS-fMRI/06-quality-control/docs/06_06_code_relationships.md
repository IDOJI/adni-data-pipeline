# 🟥 Cohort review code relationships

🟢 [statMIND](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3) (including adaptations) · 🟡 This project · Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

## 🟩 Cohort review commands

The entry point dispatches one action. Finalization uses the cohort IQM flags and visual review. Clinical assessment reads the finalized cohort.

| Script | Role | Output |
|---|---|---|
| <a id="script-06-00"></a>[06_00](../code/06_00_review_cohort.py) | Run cohort MRIQC flagging, final imaging review or clinical eligibility checks. | QC and inclusion records |
| <a id="script-06-06"></a>[06_06](../code/06_06_validate_clinical.py) | Match included scans to clinical assessments by participant and date. | Clinical match audit and validated sessions |
| <a id="script-06-07"></a>[06_07](../code/06_07_validate_inclusion.py) | Audit eligibility using source QC, clinical matches and confirmed exclusions. | Inclusion audit |

[![The cohort review entry dispatches iqms, finalize or clinical. The clinical validators exchange the matched visit table.](../../../.github/diagrams/06_00_code_commands.png)](../../../.github/diagrams/06_00_code_commands.png)

[Mermaid source](../../../.github/diagrams/06_00_code_commands.mmd) · [Dispatcher](../../03-preprocessing/code/sessionwise_preprocessing/03_01_imaging.py) · [Shared coordinator](../../support/start/support/imaging.py)

## 🟩 Standalone QC and reporting tools

The stage 04 backend also uses functions from 06_02 and 06_03 to measure motion and Euler numbers.

| Script | Role | Output |
|---|---|---|
| <a id="script-06-01"></a>[06_01](../code/06_01_motion_duration.py) | Calculate usable scan duration and frame masks from motion confounds. | Retained duration and frame masks |
| <a id="script-06-02"></a>[06_02](../code/06_02_summarize_motion_from_confounds.py) | Summarize framewise displacement for each fMRIPrep run. | Motion metrics |
| <a id="script-06-03"></a>[06_03](../code/06_03_extract_euler_from_freesurfer.py) | Extract a FreeSurfer Euler number for each hemisphere. | Hemisphere Euler values |
| <a id="script-06-04"></a>[06_04](../code/06_04_finalize_inclusion.py) | Combine motion, Euler numbers and MRIQC flags into session inclusion decisions. | Imaging decisions |
| <a id="script-06-05"></a>[06_05](../code/06_05_build_imaging_input.py) | Add participant IDs, scan dates and nearest diagnoses to included sessions. | Linked visit table |
| <a id="script-06-08"></a>[06_08](../code/06_08_collect_sample_sizes.py) | Count participants and sessions retained at each pipeline stage. | Stage counts |
| <a id="script-06-09"></a>[06_09](../code/06_09_make_sample_size_table.py) | Tabulate participants and sessions retained or dropped at each stage. | Sample-size table |
| <a id="script-06-10"></a>[06_10](../code/06_10_plot_clinical_visits.py) | Plot imaging dates and matched clinical visits on participant timelines. | Participant timelines |

[![Motion and Euler summaries feed standalone inclusion decisions. Included sessions feed clinical timelines and stage counts. A separate utility checks usable duration.](../../../.github/diagrams/06_00_code_utilities.png)](../../../.github/diagrams/06_00_code_utilities.png)

[Mermaid source](../../../.github/diagrams/06_00_code_utilities.mmd)

[Code index](../code/README.md) · [Run cohort quality control](../README.md#compute-cohort-mriqc-flags) · [Script inputs and outputs](06_00_review_cohort.md)
