# 06 · Review the cohort

```sh
python 06-quality-control/code/06_00_review_cohort.py "$STUDY" iqms
# Review the cohort flags and complete visual_review.tsv before finalizing.
python 06-quality-control/code/06_00_review_cohort.py "$STUDY" finalize --cohort-complete
python 06-quality-control/code/06_00_review_cohort.py "$STUDY" clinical
```

Review MRIQC flags, masks, alignment and surfaces across the cohort. Record each visual decision with its reviewer and date. Supply `DXSUM.csv`, `PTDEMOG.csv` and the reviewed `review/confirmed-st-absence.csv` for clinical eligibility. Open the final imaging master and `03-imaging/inclusion/inclusion_audit.tsv`. [Clinical inclusion](06_05_audit_eligibility.md) · [07 · Harmonize](../../07-harmonization/docs/07_00_harmonize.md)

## Scripts

<a id="script-origins"></a>

<!-- scripts -->
| Order | Code | Task | Input | Output | Source |
|---|---|---|---|---|---|
| 06.00 | [06_00_review_cohort.py](../code/06_00_review_cohort.py) | Compute cohort flags, finalize QC or assess clinical eligibility. | Cohort derivatives and reviews | QC and inclusion records | Project |
| 06.01 | [06_01_motion_duration.py](../code/06_01_motion_duration.py) | Evaluate motion and usable-duration criteria. | Confounds and repetition time | Retained duration and frame masks | [Local import](../../support/config/imported_sources.json) |
| 06.02 | [06_02_summarize_motion_from_confounds.py](../code/statmind/06_02_summarize_motion_from_confounds.py) | Summarize motion from fMRIPrep confounds. | Confounds table | Motion metrics | [statMIND adapted](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s8_final_qc/summarize_motion_from_confounds.py) |
| 06.03 | [06_03_extract_euler_from_freesurfer.py](../code/statmind/06_03_extract_euler_from_freesurfer.py) | Extract FreeSurfer surface Euler numbers. | Surface reconstruction logs | Hemisphere Euler values | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s8_final_qc/extract_euler_from_freesurfer.py) |
| 06.04 | [06_04_finalize_inclusion.py](../code/statmind/06_04_finalize_inclusion.py) | Combine imaging quality evidence for inclusion. | Motion, surfaces and QC | Imaging decisions | [statMIND adapted](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s8_final_qc/finalize_inclusion.py) |
| 06.05 | [06_05_build_imaging_input.py](../code/statmind/06_05_build_imaging_input.py) | Assemble the scan and clinical handoff. | Imaging and clinical sources | Linked visit table | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s9_clinical_imaging_merge/build_imaging_input.py) |
| 06.06 | [06_06_validate_clinical.py](../code/06_06_validate_clinical.py) | Match eligible imaging to clinical assessments. | Scan dates and assessments | Clinical eligibility | [Local import](../../support/config/imported_sources.json) |
| 06.07 | [06_07_validate_inclusion.py](../code/06_07_validate_inclusion.py) | Apply source QC and reviewed clinical exclusions. | Clinical and imaging evidence | Inclusion audit | Project |
| 06.08 | [06_08_collect_sample_sizes.py](../code/statmind/06_08_collect_sample_sizes.py) | Count participants and sessions by stage. | Stage records | Stage counts | [statMIND adapted](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s8_final_qc/collect_sample_sizes.py) |
| 06.09 | [06_09_make_sample_size_table.py](../code/statmind/06_09_make_sample_size_table.py) | Render the stage-level sample-size table. | Sample-size manifest | Sample-size table | [statMIND adapted](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s8_final_qc/make_sample_size_table.py) |
| 06.10 | [06_10_plot_clinical_visits.py](../code/statmind/06_10_plot_clinical_visits.py) | Plot clinical visits alongside imaging dates. | Clinical and scan dates | Participant timelines | [statMIND original](https://github.com/statMINDlab/ADNI_fMRI_protocol/blob/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3/s9_clinical_imaging_merge/adni_swimlane_clinical.py) |
<!-- /scripts -->

[All stage guides](./)
