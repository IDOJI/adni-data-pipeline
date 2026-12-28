# 01 · Check source quality

## Read the scan record

Find the Image ID in `01-selection/source-qc/image_qc.tsv`. Check `QC_REASON`, `NFQ_RAW_REASON` and the source row numbers against the original ADNI Study Files.

- **MRIQC** identifies the acquisition, series type and scanner. Use the ADNI table, separate from the MRIQC software reports.
- **Mayo** grades 1–3 pass. Grade 4 fails, −1 falls outside the passing range and `STUDY_OVERALLPASS=0` requires review. Check the assessment dates in GO/2 exports.
- **NFQ** adds the EPI `OVERALLQC` grade. Grades 1–3 pass and 4 fails. Check ambiguous matches separately from missing, blank or unrecognized grades.

## Optional exclusions

- Step 1 reads `LONI_download/clindata/DELMRSCANS.csv` when present. Use `--deleted FILE` to specify another path. Supply `IMAGEID`, `SUBJECTID`, `SCANDATE` and `DELETEDATE`. An Image ID match blocks selection. The internal QC command calls this option `--deleted-scans`.
- For a study-specific exclusion, pass `--exclusions FILE` with `IMAGE_ID`, `PTID`, `MRI_STUDY_DATE`, `MODALITY`, `REASON` and `CONFIRMED`. Each row needs a matching acquisition, a reason and affirmative confirmation.

## Inspect missing grades

`01-selection/images/10.download-for-qc-review.csv` lists identified scans eligible for separate inspection when only grade evidence is missing. These scans still need documented QC to enter a selected pair.

[ADNI T1 grades](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=89) · [Chosen series](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=454) · [NFQ](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=1822) · [ADNI4 ARC](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=2541) · [Source evidence](../../support/docs/00_09_stage_evidence.md#stage-3-a)
