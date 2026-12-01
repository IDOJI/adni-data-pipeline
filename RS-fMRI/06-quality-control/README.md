# 06 · Review the cohort

```sh
python 06-quality-control/06_00_review_cohort.py "$STUDY" iqms
# Review the cohort flags and complete visual_review.tsv before finalizing.
python 06-quality-control/06_00_review_cohort.py "$STUDY" finalize --cohort-complete
python 06-quality-control/06_00_review_cohort.py "$STUDY" clinical
```

Review MRIQC flags, masks, alignment and surfaces across the cohort. Record each visual decision with its reviewer and date. Supply `DXSUM.csv`, `PTDEMOG.csv` and the reviewed `review/confirmed-st-absence.csv` for clinical eligibility. Open the final imaging master and `03-imaging/inclusion/inclusion_audit.tsv`. [Clinical inclusion](validate_inclusion/README.md) · [07 · Harmonize](../07-harmonization/README.md)

## Scripts

<!-- scripts -->
| Order | Code | Task | Input | Output |
|---|---|---|---|---|
| 06.00 | [06_00_review_cohort.py](06_00_review_cohort.py) | Compute cohort flags, finalize QC or assess clinical eligibility. | Cohort derivatives and reviews | QC and inclusion records |
| 06.01 | [06_01_motion_duration.py](motion_duration_qc/06_01_motion_duration.py) | Evaluate motion and usable-duration criteria. | Confounds and repetition time | Retained duration and frame masks |
| 06.02 | [06_02_summarize_motion_from_confounds.py](final_qc/06_02_summarize_motion_from_confounds.py) | Summarize motion from fMRIPrep confounds. | Confounds table | Motion metrics |
| 06.03 | [06_03_extract_euler_from_freesurfer.py](final_qc/06_03_extract_euler_from_freesurfer.py) | Extract FreeSurfer surface Euler numbers. | Surface reconstruction logs | Hemisphere Euler values |
| 06.04 | [06_04_finalize_inclusion.py](final_qc/06_04_finalize_inclusion.py) | Combine imaging quality evidence for inclusion. | Motion, surfaces and QC | Imaging decisions |
| 06.05 | [06_05_build_imaging_input.py](clinical_imaging_merge/06_05_build_imaging_input.py) | Assemble the scan and clinical handoff. | Imaging and clinical sources | Linked visit table |
| 06.06 | [06_06_validate_clinical.py](validate_clinical/06_06_validate_clinical.py) | Match eligible imaging to clinical assessments. | Scan dates and assessments | Clinical eligibility |
| 06.07 | [06_07_validate_inclusion.py](validate_inclusion/06_07_validate_inclusion.py) | Apply source QC and reviewed clinical exclusions. | Clinical and imaging evidence | Inclusion audit |
| 06.08 | [06_08_collect_sample_sizes.py](final_qc/06_08_collect_sample_sizes.py) | Count participants and sessions by stage. | Stage records | Stage counts |
| 06.09 | [06_09_make_sample_size_table.py](final_qc/06_09_make_sample_size_table.py) | Render the stage-level sample-size table. | Sample-size manifest | Sample-size table |
| 06.10 | [06_10_plot_clinical_visits.py](clinical_imaging_merge/06_10_plot_clinical_visits.py) | Plot clinical visits alongside imaging dates. | Clinical and scan dates | Participant timelines |
<!-- /scripts -->
