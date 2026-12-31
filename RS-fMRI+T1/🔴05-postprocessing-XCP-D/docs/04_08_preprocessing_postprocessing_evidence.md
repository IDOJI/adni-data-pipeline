# Resting-state fMRI methods

Nine studies used fMRIPrep and XCP-D for resting-state data, sometimes in a replication dataset or alongside task fMRI. Compare the same dataset and endpoint when selecting settings.

## Study profile

The verified ADNI BOLD–T1w workflow uses fMRIPrep 25.2.7 and XCP-D 26.2.0. Sessionwise preprocessing uses anatomy-based SyN, ignores acquired field maps and generates FreeSurfer surfaces and 91k CIFTI. XCP-D selects the 2 mm MNI152NLin6Asym NIfTI.

The profile uses 36P with global signal regression (GSR), despiking and automatic non-steady-state removal. Run screening uses mean framewise displacement (FD) above 0.5 mm or more than 30% of frames above 0.5 mm. Frame censoring uses FD above 0.3 mm, unfiltered motion, a 50 mm radius and a minimum retained duration of 240 seconds.

The 0.01–0.08 Hz Butterworth filter uses order parameter 2. A separate denoised image uses 6 mm smoothing. The minimum parcel coverage for 4S256Parcels is 0.5. Per-run outputs include regional time series, Pearson functional connectivity (FC), ALFF, ReHo and QC.

[fMRIPrep options](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_04_process_sessionwise.md#what-the-fmriprep-options-do) · [XCP-D options](04_01_denoise_and_check_results.md#what-the-xcp-d-options-do) · [Seeded profile](../code/config/xcpd_linc.seeded.example.json)

## Check functional-to-anatomical alignment

Open the original fMRIPrep HTML and toggle between the BOLD reference and T1w. Follow the ventricles and corpus callosum across several slices and all three planes. A consistent offset between the intensity boundaries across views warrants review. Dark or compressed BOLD regions can also reflect signal loss or susceptibility distortion. Use both source images to interpret the red contours.

Provins et al. describe this panel in §2.4.3.6 and give whole-brain voxel-wise exclusion criteria in Table 3. Figure 2B–C shows frontal signal loss across planes. Supplementary Figure 11 illustrates residual distortion. [Paper, figures and supplement](https://doi.org/10.3389/fnimg.2022.1073734).

Glen et al., Figure 2, compares tissue edges in two candidate left/right orientations. Follow corresponding internal structures across slices. [Figure 2 and interpretation](https://doi.org/10.3389/fninf.2020.00018).

## Published workflows

Versions follow fMRIPrep → XCP-D. NR means the cited passage gives no setting. Frequencies are in Hz and smoothing widths are FWHM. Distinguish participant exclusion, interpolation during filtering and final frame removal.

### Luo et al.

**Luo et al. (2024), Nature Communications.** *Functional connectivity development along the sensorimotor-association axis enhances the cortical hierarchy.* [DOI](https://doi.org/10.1038/s41467-024-47748-w) · [Methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC11045762/)

PNC 20.2.3 → 0.3.2, NKI 20.2.3 → 0.0.8, HCP-D 22.0.2 → 0.3.0 and HBN 22.0.2 → 0.3.2. The main analysis combined rest and available task runs, with a rest-only sensitivity analysis. Cohort-specific distortion correction included reverse-phase encoding. The workflow used MNI152NLin6Asym, 91k CIFTI, 36 terms with GSR, despiking and a 50 mm FD radius. Mean centering and linear detrending were reported. FD cutoff, final frame removal, passband and smoothing were NR in the postprocessing passage. Primary cortical Pearson FC used Schaefer 200 with 17 networks. Sensitivity analyses used Schaefer 400, HCP-MMP and Gordon.

### Li et al.

**Li et al. (2026), Nature Communications.** *Multimodal evidence for hippocampal engagement and modulation by functional connectivity-guided parietal TMS.* [DOI](https://doi.org/10.1038/s41467-026-70346-x) · [Full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC13096217/)

Versions NR. The TMS–iEEG pre-implantation and healthy TMS-fMRI baseline scans used reverse-phase field maps, 36 terms with GSR, six initial volumes removed in preprocessing, 0.008–0.08 Hz and 6 mm smoothing. Frames above 0.5 mm FD were interpolated for filtering and then removed. Seed-based FC linked hippocampal and stimulation-site ROIs. Task and stimulation responses had separate analyses.

### Kim et al.

**Kim et al. (2025), Nature Communications.** *Inferring intrinsic neural timescales using optimal control theory.* [DOI](https://doi.org/10.1038/s41467-025-66542-w) · [Full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC12748979/) · [Supplement §4.15](https://media.springernature.com/original/springer-static/esm/art%3A10.1038%2Fs41467-025-66542-w/MediaObjects/41467_2025_66542_MOESM1_ESM.pdf)

MICA-MICs adult replication data used 24.1.1 → NR, 36P with GSR, despiking, second-order 0.01–0.08 Hz filtering and 6 mm smoothing. fMRIPrep flagged FD above 0.5 mm or standardized DVARS above 1.5. The supplement gives no separate XCP-D censoring cutoff. Timescale analysis used Schaefer 400. The boilerplate also lists Schaefer 100 and 200 and 4S156, 256 and 456. The primary HCP Young Adult analysis used HCP preprocessing.

### Byeon et al.

**Byeon et al. (2026), Nature Communications.** *Developmental variations in recurrent spatiotemporal brain propagations from childhood to adulthood.* [DOI](https://doi.org/10.1038/s41467-025-67754-w) · [Full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC12847918/)

The NKI-Rockland Sample replication used grayordinates, 36 terms with GSR, 0.01–0.08 Hz and Schaefer 200 with 17 networks for complex PCA of brain propagation. Versions, censoring threshold and smoothing were NR for NKI-RS. The 2 mm smoothing and mean FD below 0.2 mm sensitivity criterion concern the separately processed HCP cohorts and HCP-D respectively.

### Wu et al.

**Wu et al. (2026), Molecular Psychiatry.** *Optimizing brain functional–structural architecture with cTBS to reduce relapse in alcohol use disorder: a randomized controlled trial.* [DOI](https://doi.org/10.1038/s41380-026-03747-5) · [Full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC13736624/) · [Supplementary Methods](https://media.springernature.com/original/springer-static/esm/art%3A10.1038%2Fs41380-026-03747-5/MediaObjects/41380_2026_3747_MOESM1_ESM.pdf)

Before and after intervention, eight-minute scans with 240 volumes used 23.1.4 → 0.9.0, 36P with GSR, despiking, second-order 0.01–0.08 Hz filtering and 6 mm smoothing. Ten volumes were discarded. FD above 0.5 mm with a 66.70 mm radius triggered interpolation and later removal. Brainnetome 246 regional mean ALFF fed non-negative matrix factorization.

### Zeng et al.

**Zeng et al. (2026), Nature Communications.** *OFC-induced network modularity improves positive symptoms and attentional alertness in schizophrenia: a combined rTMS-fMRI study.* [DOI](https://doi.org/10.1038/s41467-026-72917-4) · [Full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC13392451/)

Active and sham rTMS scans used 23.1.4 → NR, 2 mm MNI152NLin6Asym, 36 terms with GSR, AFNI despiking, second-order 0.01–0.08 Hz filtering and 6 mm smoothing. Ten initial volumes were removed. Filtered FD above 0.5 mm triggered cubic-spline interpolation. Final frame removal was NR. Sliding-window FC retained 219 ROIs from Power 264 plus an orbitofrontal stimulation ROI.

### Abdolalizadeh et al.

**Abdolalizadeh et al. (2026), npj Parkinson’s Disease.** *Dopamine-related alterations in functional brain network dynamic reconfiguration in Parkinson’s disease.* [DOI](https://doi.org/10.1038/s41531-026-01466-w) · [Full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC13388714/)

PPMI early drug-naïve Parkinson’s disease and control scans, with one-year follow-up in a patient subset, used 20.2.7 → 0.5.0 and MNI152NLin6Asym. `acompcor_gsr` included tissue components, motion and global signal. The workflow recensored frames above 0.5 mm FD and used 0.008–0.1 Hz and unsmoothed output. Dynamic FC and network reconfiguration used Schaefer 400 with 17 networks plus 50 Melbourne subcortical regions. Sensitivity analyses used Glasser cortex.

### Gao et al.

**Gao et al. (2025), Translational Psychiatry.** *Abnormal cortical topographic patterns associated with auditory verbal hallucination in first-episode schizophrenia.* [DOI](https://doi.org/10.1038/s41398-025-03748-y) · [Full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC12783108/) · [Supplementary Methods](https://media.springernature.com/original/springer-static/esm/art%3A10.1038%2Fs41398-025-03748-y/MediaObjects/41398_2025_3748_MOESM1_ESM.docx)

First-episode drug-naïve schizophrenia groups with and without hallucinations and matched controls used 20.2.0 → NR, CIFTI denoising without susceptibility distortion correction, 36P with GSR, despiking, second-order 0.01–0.08 Hz filtering and 6 mm surface smoothing. Mean FD above 0.25 mm excluded participants. Frames above 0.3 mm FD with a 50 mm radius were interpolated for filtering and then removed. Schaefer 400 with seven Yeo networks supported connectivity gradients and imaging–transcriptomic mapping.

### Huang et al.

**Huang et al. (2026), Scientific Data.** *An open fMRI resource for studying human brain function and covert consciousness under anesthesia.* [DOI](https://doi.org/10.1038/s41597-025-06442-2) · [Full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC12858839/)

OpenNeuro ds006623 includes two ten-minute rest runs and four task runs. The workflow used 23.2.1 → 0.10.6, MNI152NLin2009cAsym volumes and four variants combining 36P with GSR or 32 terms without GSR with either 0.008–0.1 Hz band-pass or high-pass above 0.008 Hz. FD was reported for QC. A fixed frame-removal threshold was NR. The band-pass workflow used 6 mm smoothing and unsmoothed FC inputs. Multiple 4S resolutions including 256, Glasser, Gordon, Tian and HCP subcortical atlases supported regional time series, Pearson FC, ALFF and ReHo.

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
