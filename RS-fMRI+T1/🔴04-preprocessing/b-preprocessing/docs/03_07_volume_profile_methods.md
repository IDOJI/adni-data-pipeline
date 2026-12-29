# Volume pilot methods

Use this draft only for the [volume-only aCompCor pilot](03_06_run_volume_profile.md). The newer 36P/LINC workflow has different methods. Reconcile every past-tense statement with private `TEST_RESULTS.md`, per-run logs and reviewer decisions before reporting results. Keep the generated `CITATION.md` and bibliography from each program.

## Pilot workflow

[![Volume workflow from BIDS validation through fMRIPrep, XCP-D, output checks and the run inclusion decision.](../../../../.github/diagrams/03_07_volume_profile.png)](../../../../.github/diagrams/03_07_volume_profile.png)

[Mermaid source](../../../../.github/diagrams/03_07_volume_profile.mmd)

Retain excluded runs and their outputs. Record execution, automated eligibility, visual review and final inclusion separately.

## Methods draft

T1-weighted and resting-state functional MRI data were supplied in Brain Imaging Data Structure (BIDS) format and processed separately for each participant and visit using version-pinned Docker containers. Acquisition-specific metadata, including repetition time (TR), echo time, phase-encoding direction, total readout time and slice timing, were retained. ADNI phase was checked against the corresponding NFQ records. The processing framework was informed by the ADNI-specific workflow of Rutherford et al. (2026, preprint) and the ADNI3 fMRIPrep-to-XCP-D application of Leone et al. (2024), with acquisition differences described by Arani et al. (2024). Wang, Chen and Qiao (2026) provide an additional ADNI3/ADNI4 analysis precedent using GRETNA. The present workflow adapts these precedents and does not reproduce any one of them exactly.

Spatial preprocessing used fMRIPrep 25.2.7 (Esteban et al., 2019), with BIDS validation enabled. Structural processing included intensity nonuniformity correction, brain extraction, tissue segmentation and nonlinear normalization to MNI152NLin2009cAsym space. Functional processing included head-motion estimation, slice-timing correction using the acquisition metadata, BOLD-to-anatomical registration and resampling into standard space at 2-mm isotropic resolution. Each visit used its own anatomical reference. Surface reconstruction was disabled. Because the pilot BIDS inputs contained no field maps, anatomy-based SyN susceptibility distortion correction was applied, and its execution was verified in the generated reports. Correction failures were treated as processing errors.

Postprocessing used XCP-D 26.2.0 (Mehta et al., 2024). Initial non-steady-state volumes identified by fMRIPrep were removed automatically. The nuisance model included five aCompCor components from white matter and five from cerebrospinal fluid, the six rigid-body motion parameters and their temporal derivatives, and the corresponding cosine basis terms. Global signal regression and despiking were disabled. Framewise displacement (FD) was calculated without respiratory filtering using a 50-mm head radius, and volumes with FD greater than 0.5 mm were censored. Design matrices, motion traces and censor masks were retained for verification.

Within the selected XCP-D workflow, high-motion samples were interpolated internally for filtering, and the BOLD data and confounds were detrended, centered and temporally filtered at 0.01–0.08 Hz using a Butterworth filter with its order parameter set to two. Nuisance coefficients were estimated from retained low-motion samples, and censored samples were omitted from the final time series. Run-level eligibility required at least 240 seconds of retained data and no more than 30% motion censoring among post-dummy volumes. The 240-second minimum was a project adaptation for shorter ADNI4 acquisitions, specified before full-cohort analysis. Both unsmoothed denoised images and images smoothed with a 6-mm full-width-at-half-maximum Gaussian kernel were retained. Visits were not concatenated, and acquisition TRs were not resampled to a common TR.

Technical quality control checked input-file integrity, image dimensions and units, TR, confound/censor-mask alignment, retained duration, finite image values and successful software execution. Selected reports and image mosaics were inspected for extraction, tissue boundaries, registration, distortion correction, coverage and temporal artifacts. Technical completion and automated motion/duration eligibility were recorded separately from the final research inclusion decision. Original frame indices were preserved alongside censored outputs so that subsequent temporal analyses could account for gaps in sampling.

## Check the run records

Confirm that each input was mounted read-only. Report the actual slice-timing reference offset from each generated command. Keep per-visit values in the private record and avoid assuming TR/2. Compare the design matrix, censor mask and [independent audit](../code/volume_workflow/_03_23_audit_outputs.py) against the stated model and eligibility thresholds.

## NIfTI metadata verification

Compare the smoothed image’s spatial and temporal units with its unsmoothed derivative and JSON repetition time. The [header repair](../code/volume_workflow/_03_24_repair_xcpd_metadata.py) handles the missing units observed with the pinned XCP-D workflow. It preserves the original compressed image, corrects only the header and checks that decompressed voxel data and spatial transforms remain unchanged. Keep each correction record with the private archive.

## Report the completed cohort

| Item | Required final value |
|---|---|
| Participants and visits | ADNI3/ADNI4 counts before and after QC, identifying repeated participants |
| Acquisition | TR/TE, voxel size, run duration, multiband factor, site and scanner distributions |
| Input limitations | Missing or unusable field maps, missing metadata, coverage limitations |
| Software | Exact tags and image digests, fMRIPrep and XCP-D generated citations |
| Dummy volumes | Counts and distribution, obtained from actual confounds |
| Motion | FD distributions, censor percentages, retained seconds by group/site/phase |
| Confounds | Actual selected components and design rank, any deviations or missing columns |
| Spatial QC | Reviewer, date, decision and reason for extraction/registration/coverage exclusions |
| Final stream | Unsmoothed or 6-mm smoothed output chosen for the stated analysis endpoint |

Limit claims to the participants and visits actually processed. This pilot omitted ICA-AROMA, acquired field-map correction, FreeSurfer surfaces, global signal regression, atlas extraction, ComBat harmonization, ALFF and ReHo. See [the evidence review](03_08_volume_profile_evidence.md) for study-specific adaptations.

## Core references

- [Esteban et al., 2019 — fMRIPrep](https://doi.org/10.1038/s41592-018-0235-4)
- [Mehta et al., 2024 — XCP-D](https://doi.org/10.1162/imag_a_00257)
- [Wang, Chen & Qiao, 2026 — direct ADNI3/ADNI4 analysis, DOI 10.1016/j.media.2026.104124](https://www.sciencedirect.com/science/article/pii/S1361841526001933)
- [Rutherford et al., 2026 — ADNI preprocessing/QC preprint](https://arxiv.org/abs/2602.03278)
- [Leone et al., 2024 — ADNI3 fMRIPrep/XCP-D application](https://onlinelibrary.wiley.com/doi/full/10.1002/hbm.70081)
- [Arani et al., 2024 — ADNI MR acquisition protocol](https://alz-journals.onlinelibrary.wiley.com/doi/full/10.1002/alz.14162)
