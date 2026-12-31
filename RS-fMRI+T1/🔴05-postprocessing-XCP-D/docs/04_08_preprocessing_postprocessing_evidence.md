# Resting-state fMRI methods

Compare settings by dataset and endpoint across nine studies.

## Study profile

| Stage | ADNI settings |
|---|---|
| fMRIPrep 25.2.7 | Sessionwise SyN when eligible, field maps ignored, FreeSurfer and 91k CIFTI |
| XCP-D 26.2.0 | 2 mm MNI152NLin6Asym NIfTI, 36P with global signal regression (GSR), despiking and automatic dummy removal |
| Run screening | Mean framewise displacement (FD) above 0.5 mm or over 30% of frames above 0.5 mm |
| Censoring | FD above 0.3 mm, unfiltered motion, 50 mm radius, minimum 240 retained seconds |
| Filtering | Butterworth 0.01–0.08 Hz, order 2, separate 6 mm smoothed output |
| Per run | 4S256Parcels at 0.5 minimum coverage, time series, Pearson FC, ALFF, ReHo and QC |

[fMRIPrep options](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_04_process_sessionwise.md#what-the-fmriprep-options-do) · [XCP-D options](04_01_denoise_and_check_results.md#what-the-xcp-d-options-do) · [Seeded profile](../code/config/xcpd_linc.seeded.example.json)

## Check functional-to-anatomical alignment

Toggle BOLD and T1w in the fMRIPrep report. Check ventricles and corpus callosum across slices and planes. Review persistent offsets. Compare both images to distinguish misalignment from signal loss or distortion.

Provins et al. describe this panel in §2.4.3.6 and give whole-brain voxel-wise exclusion criteria in Table 3. Figure 2B–C shows frontal signal loss across planes. Supplementary Figure 11 illustrates residual distortion. [Paper, figures and supplement](https://doi.org/10.3389/fnimg.2022.1073734).

Glen et al., Figure 2, compares tissue edges in two candidate left/right orientations. Follow corresponding internal structures across slices. [Figure 2 and interpretation](https://doi.org/10.3389/fninf.2020.00018).

## Published workflows

Versions · fMRIPrep → XCP-D. NR · unreported. Frequencies in Hz, smoothing in mm FWHM.

### Luo et al.

**Luo et al. (2024), Nature Communications.** *Functional connectivity development along the sensorimotor-association axis enhances the cortical hierarchy.* [DOI](https://doi.org/10.1038/s41467-024-47748-w) · [Methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC11045762/)

PNC 20.2.3 → 0.3.2, NKI 20.2.3 → 0.0.8, HCP-D 22.0.2 → 0.3.0, HBN 22.0.2 → 0.3.2. Rest and tasks with rest-only sensitivity. Cohort-specific distortion correction, MNI152NLin6Asym, 91k CIFTI, 36 terms with GSR, despiking, 50 mm radius, centering and detrending. FD cutoff, removal, filtering and smoothing NR. Pearson FC used Schaefer 200/17 networks, with Schaefer 400, HCP-MMP and Gordon checks.

### Li et al.

**Li et al. (2026), Nature Communications.** *Multimodal evidence for hippocampal engagement and modulation by functional connectivity-guided parietal TMS.* [DOI](https://doi.org/10.1038/s41467-026-70346-x) · [Full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC13096217/)

Versions NR. TMS–iEEG and TMS-fMRI baselines used reverse-phase maps, 36 terms with GSR, six dummy volumes, 0.008–0.08 Hz and 6 mm smoothing. FD above 0.5 mm triggered interpolation then removal. Seed FC linked hippocampal and stimulation ROIs.

### Kim et al.

**Kim et al. (2025), Nature Communications.** *Inferring intrinsic neural timescales using optimal control theory.* [DOI](https://doi.org/10.1038/s41467-025-66542-w) · [Full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC12748979/) · [Supplement §4.15](https://media.springernature.com/original/springer-static/esm/art%3A10.1038%2Fs41467-025-66542-w/MediaObjects/41467_2025_66542_MOESM1_ESM.pdf)

MICA-MICs replication · 24.1.1 → NR, 36P with GSR, despiking, order 2 at 0.01–0.08 Hz and 6 mm smoothing. fMRIPrep flagged FD above 0.5 mm or standardized DVARS above 1.5. XCP-D cutoff NR. Timescales used Schaefer 400. Primary HCP data used HCP preprocessing.

### Byeon et al.

**Byeon et al. (2026), Nature Communications.** *Developmental variations in recurrent spatiotemporal brain propagations from childhood to adulthood.* [DOI](https://doi.org/10.1038/s41467-025-67754-w) · [Full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC12847918/)

NKI-Rockland replication · grayordinates, 36 terms with GSR, 0.01–0.08 Hz, Schaefer 200/17 networks for complex PCA. Versions, censoring and smoothing NR. HCP used 2 mm smoothing and HCP-D tested mean FD below 0.2 mm.

### Wu et al.

**Wu et al. (2026), Molecular Psychiatry.** *Optimizing brain functional–structural architecture with cTBS to reduce relapse in alcohol use disorder: a randomized controlled trial.* [DOI](https://doi.org/10.1038/s41380-026-03747-5) · [Full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC13736624/) · [Supplementary Methods](https://media.springernature.com/original/springer-static/esm/art%3A10.1038%2Fs41380-026-03747-5/MediaObjects/41380_2026_3747_MOESM1_ESM.pdf)

Pre/post intervention · 240 volumes over eight minutes, 23.1.4 → 0.9.0, 36P with GSR, despiking, order 2 at 0.01–0.08 Hz, 6 mm smoothing. Ten volumes discarded. FD above 0.5 mm (66.70 mm radius) triggered interpolation then removal. Brainnetome 246 ALFF informed matrix factorization.

### Zeng et al.

**Zeng et al. (2026), Nature Communications.** *OFC-induced network modularity improves positive symptoms and attentional alertness in schizophrenia: a combined rTMS-fMRI study.* [DOI](https://doi.org/10.1038/s41467-026-72917-4) · [Full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC13392451/)

Active/sham rTMS · 23.1.4 → NR, 2 mm MNI152NLin6Asym, 36 terms with GSR, AFNI despiking, order 2 at 0.01–0.08 Hz, 6 mm smoothing. Ten volumes discarded. Filtered FD above 0.5 mm triggered spline interpolation. Final removal NR. Sliding-window FC used 219 Power ROIs plus one orbitofrontal ROI.

### Abdolalizadeh et al.

**Abdolalizadeh et al. (2026), npj Parkinson’s Disease.** *Dopamine-related alterations in functional brain network dynamic reconfiguration in Parkinson’s disease.* [DOI](https://doi.org/10.1038/s41531-026-01466-w) · [Full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC13388714/)

PPMI Parkinson’s disease and controls · 20.2.7 → 0.5.0, MNI152NLin6Asym, `acompcor_gsr`, FD above 0.5 mm recensored, 0.008–0.1 Hz, unsmoothed. Dynamic FC used Schaefer 400/17 networks plus 50 Melbourne subcortical regions. Sensitivity analysis used Glasser cortex.

### Gao et al.

**Gao et al. (2025), Translational Psychiatry.** *Abnormal cortical topographic patterns associated with auditory verbal hallucination in first-episode schizophrenia.* [DOI](https://doi.org/10.1038/s41398-025-03748-y) · [Full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC12783108/) · [Supplementary Methods](https://media.springernature.com/original/springer-static/esm/art%3A10.1038%2Fs41398-025-03748-y/MediaObjects/41398_2025_3748_MOESM1_ESM.docx)

First-episode schizophrenia and controls · 20.2.0 → NR, CIFTI without distortion correction, 36P with GSR, despiking, order 2 at 0.01–0.08 Hz, 6 mm surface smoothing. Mean FD above 0.25 mm excluded participants. FD above 0.3 mm (50 mm radius) triggered interpolation then removal. Schaefer 400/7 networks supported gradients and transcriptomic mapping.

### Huang et al.

**Huang et al. (2026), Scientific Data.** *An open fMRI resource for studying human brain function and covert consciousness under anesthesia.* [DOI](https://doi.org/10.1038/s41597-025-06442-2) · [Full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC12858839/)

OpenNeuro ds006623 · two ten-minute rest and four task runs, 23.2.1 → 0.10.6, MNI152NLin2009cAsym. Four variants combined 36P with GSR or 32 terms without GSR with 0.008–0.1 Hz band-pass or 0.008 Hz high-pass. FD for QC, removal threshold NR. Band-pass used 6 mm smoothing and unsmoothed FC inputs. Atlases included 4S256, Glasser, Gordon, Tian and HCP subcortex.

Byeon et al. appeared on 10 January 2026. Gao et al. appeared online on 27 November 2025 and in the 2026 volume. [Byeon publication record](https://www.nature.com/articles/s41467-025-67754-w) · [Gao publication record](https://www.nature.com/articles/s41398-025-03748-y)

## Software citations and public data

- **Mehta et al. (2024), Imaging Neuroscience.** *XCP-D: A robust pipeline for the post-processing of fMRI data.* Cite this methods paper for the software and its denoising design. [DOI](https://doi.org/10.1162/imag_a_00257) · [Full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC12288603/)
- **Esteban et al. (2019), Nature Methods.** *fMRIPrep: a robust preprocessing pipeline for functional MRI.* Cite this paper for fMRIPrep and record the version and options actually used. [DOI](https://doi.org/10.1038/s41592-018-0235-4)
- **Huang et al., reproducible outputs.** The dataset includes raw scans, fMRIPrep derivatives, XCP-D derivatives and pipeline scripts in its `code/` directory. The analysis repository provides code for functional connectivity and integration–segregation calculations. [OpenNeuro dataset DOI](https://doi.org/10.18112/openneuro.ds006623.v1.0.0) · [Analysis code](https://github.com/janghw4/Anesthesia-fMRI-functional-connectivity-and-balance-calculation)

## Journal metrics

| Journal | 2025 JIF |
|---|---:|
| Nature Communications | [18.1](https://www.nature.com/ncomms/journal-impact) |
| Molecular Psychiatry | [10.4](https://www.nature.com/mp/journal-information) |
| npj Parkinson’s Disease | [8.5](https://www.nature.com/npjparkd/journal-impact) |
| Translational Psychiatry | [7.5](https://www.nature.com/tp/journal-information) |
| Scientific Data | [7.2](https://www.nature.com/sdata/journal-impact) |
