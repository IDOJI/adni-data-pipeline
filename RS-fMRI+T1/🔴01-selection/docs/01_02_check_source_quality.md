# Check source quality and exclusions

## Match the tables

Use `MRIQC.csv` to identify the acquisition. Selection requires passing Mayo grades for both images and a passing NFQ grade for the BOLD scan. Missing grade tables allow the audit to run but leave affected scans without selection evidence.

- For GO/2, use `MAYO_GO2.csv` (`--go2-qc`). For ADNI3, use `MAYO_ADNI3.csv` (`--adni3-qc`). ADNI4 stays under review.
- For BOLD scans, supply `NFQ.csv`. Use `--nfq FILE` once per export if there are several.

## Read the scan record

Find the Image ID in `Step01_selection/2.selected-data/source-qc/image_qc.tsv`. Check `QC_REASON`, `NFQ_RAW_REASON` and the source row numbers against the original ADNI Study Files.

- **MRIQC** — Check series type and scanner against the ADNI Study File. MRIQC software reports are separate.
- **Mayo** grades 1–3 pass. Grade 4 fails, −1 falls outside the passing range and `STUDY_OVERALLPASS=0` requires review. Check the assessment dates in GO/2 exports.
- **NFQ** adds the `OVERALLQC` grade for the BOLD scan. Grades 1–3 pass and 4 fails. Check ambiguous matches separately from missing, blank or unrecognized grades.

## Optional exclusions

- **Deletion records** — Step 1 reads `Step01_selection/1.clinical-data/DELMRSCANS.csv` only when present. Use `--deleted FILE` to specify another path. Supply `IMAGEID`, `SUBJECTID`, `SCANDATE` and `DELETEDATE`. An Image ID match blocks selection.
- **Study exclusions** — Pass `--exclusions FILE` with `IMAGE_ID`, `PTID`, `MRI_STUDY_DATE`, `MODALITY`, `REASON` and `CONFIRMED`. Each row needs a matching acquisition, a reason and affirmative confirmation.

## Inspect missing grades

`Step01_selection/2.selected-data/10.download-for-qc-review.csv` lists identified scans eligible for separate inspection when only grade evidence is missing. These scans still need documented QC to enter a selected pair.

[ADNI T1 grades](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=89) · [Chosen series](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=454) · [NFQ](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=1822) · [ADNI4 ARC](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=2541) · [Source evidence](../../support/docs/00_09_stage_evidence.md#stage-3-a)
