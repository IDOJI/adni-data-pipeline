# Evidence for the volume pilot

The October 28, 2026 review found a direct ADNI3/ADNI4 analysis using GRETNA. It did not confirm a paper documenting fMRIPrep use in an actual ADNI4 cohort. The [volume-only aCompCor pilot](03_07_volume_profile_methods.md) adapts methods from earlier studies. These findings do not establish the validity of the separate 36P/LINC workflow.

## Compare the ADNI studies

| Study | Methods reported | Limits for this pilot |
|---|---|---|
| [Wang, Chen & Qiao (2026)](https://doi.org/10.1016/j.media.2026.104124), Medical Image Analysis | ADNI3 and ADNI4. Section 4.3 reports 104 ADNI4 participants (59 CN, 45 MCI), TR 1.5 s, TE 0.03 s, 90 nodes and 200 time points. | GRETNA analysis. Several ADNI4 processing choices remain unclear. |
| [Rutherford et al. (2026)](https://doi.org/10.21203/rs.3.rs-11132707/v1), Research Square and arXiv preprint | ADNI GO/2/3. [Manuscript v3](https://arxiv.org/pdf/2602.03278v3) (September 4, 2026) used fMRIPrep 25.2.3, MRIQC 24.0.2, FreeSurfer surfaces and Euler QC. FD threshold 0.5 mm. Excluded runs with over 30% censored frames or under five retained minutes. | Clinica conversion excluded ADNI4. Five retained minutes are difficult to achieve in a five-minute acquisition. The public example uses fMRIPrep 24.0.0. |
| [Canal-Garcia et al. (2024)](https://adni.loni.usc.edu/adni-publications/Canal-Garcia_2024_Dynamic%20multilayer%20functiona.pdf), Cerebral Cortex, DOI 10.1093/cercor/bhad542 | ADNI3. *Dynamic multilayer functional connectivity detects preclinical and clinical Alzheimer’s disease*. fMRIPrep 20.2.4, two initial volumes removed, motion and slice timing correction, 2 mm MNI152, 24 motion parameters, WM/CSF noise handling and 0.01 Hz high-pass. | Does not establish the pilot’s aCompCor, 0.08 Hz low-pass or 6 mm smoothing settings. |
| [Billaud & Yu (2025)](https://direct.mit.edu/netn/article-pdf/doi/10.1162/netn_a_00461/2513016/netn_a_00461.pdf), Network Neuroscience, DOI 10.1162/netn_a_00461 | ADNI3. *Structure–function coupling using fixel-based analysis and functional magnetic resonance imaging in Alzheimer’s disease and mild cognitive impairment*. fMRIPrep 20.2.5, AFNI slice timing, MCFLIRT, FreeSurfer bbregister with nine degrees of freedom and MNI transformation. Nilearn modeled six motion parameters, WM/CSF/global signal, derivatives and cosines. | Used global signal regression, 5 mm smoothing and 0.1 Hz low-pass. Excluded runs when over 20% of volumes had relative RMS above 0.25. The pilot uses Power FD. |
| [Arani et al. (2024)](https://alz-journals.onlinelibrary.wiley.com/doi/full/10.1002/alz.14162), DOI 10.1002/alz.14162 | *Design and validation of the ADNI MR protocol*. Basic BOLD TR 1.5 s, advanced 0.6 s and legacy scanners 3 s. Duration fell from 10 minutes in ADNI3 to five minutes in ADNI4. | Check TR and duration against each sidecar and NIfTI. Acquisition specifications alone cannot validate cohort processing. |

The [Rutherford preprint](https://pubmed.ncbi.nlm.nih.gov/42926671/), *A Pipeline for ADNI Resting-State Functional MRI Processing and Quality Control*, describes the [source workflow](03_12_script_reference.md#script-origins). Find its example settings and final QC instructions in `config/config_adni.yaml` and `s8_final_qc/README.md` in the original repository.

## Interpret the ADNI4 evidence

**Wang, Chen & Qiao.** *Continuous-time causal distribution learning with identifiability for brain dynamic effective connectivity inference* appeared online May 13, 2026, volume 112, article 104124. The review compared indexed [publisher text from §4.3](https://www.sciencedirect.com/science/article/pii/S1361841526001933) with [PubMed metadata](https://pubmed.ncbi.nlm.nih.gov/42134283/). Direct access returned HTTP 403 and PDF retrieval remained unconfirmed.

- The opening ADNI3 EMCI/LMCI description and Table 7 report GRETNA stabilization, motion correction, normalization, smoothing, 0.01–0.08 Hz filtering, AAL90 and 187 time points.
- The later ADNI4 paragraph and Figure 9(a) establish a separate cohort. Keep the 10-minute, TR 3 s, 187-time-point description specific to ADNI3. ADNI4 dummy counts, regressors, motion cutoff, smoothing width, distortion correction and normalization space remain unconfirmed.
- Earlier simulations and §4.2 Starplus task fMRI cannot establish the ADNI settings. The regional data in §4.3 leave the complete BIDS-to-fMRIPrep procedure unspecified.

**Down et al. (2026).** The bioRxiv preprint *Synergistic and redundant information dynamics are modulated by Alzheimer’s disease and cognitive impairment* ([PubMed](https://pubmed.ncbi.nlm.nih.gov/41757079/), [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC12934565/), DOI 10.64898/2026.02.18.706630) mentions ADNI3/ADNI4. Indexed methods describe selecting the latest scan per participant from 2,907 ten-minute scans acquired before November 22, 2023. The review confirmed fMRIPrep 23.0.2 and Clinica ADNI-to-BIDS, but could not verify phase-specific counts, an ADNI4 scan list or custom nuisance and filter settings. The reported 10-minute acquisitions with TR 3 or 0.6 s leave the five-minute ADNI4 protocols with TR 1.5 or 0.6 s unresolved.

**Leone et al. (2024).** *Beyond Focal Lesions: Dynamical Network Effects of White Matter Hyperintensities* ([PubMed](https://pubmed.ncbi.nlm.nih.gov/39624946/), [§§2.1–2.2](https://onlinelibrary.wiley.com/doi/full/10.1002/hbm.70081), DOI 10.1002/hbm.70081) analyzed 188 of 363 initial ADNI3 participants. This peer-reviewed application used fMRIPrep 21.0.4 followed by XCP-D, removed four initial time points and used nonaggressive ICA-AROMA, six motion parameters and derivatives, WM/CSF noise handling, AAL90, demeaning, detrending and 0.04–0.07 Hz filtering. The reviewed sections leave the XCP-D version, smoothing and motion cutoff unspecified.

## Trace the pilot settings

| Choice | Basis and checks |
|---|---|
| fMRIPrep 25.2.7 in Docker | [MCFLIRT motion-parameter and BOLD-mask fixes](https://fmriprep.org/en/25.2.7/changes.html) affecting 25.0.0–25.2.6 informed the update from Rutherford’s 25.2.3. Record actual versions, image digests and any changes. |
| MNI152NLin2009cAsym at 2 mm, `--fs-no-reconall` | The project chose a shared volume space and omitted surfaces, CIFTI and Euler checks to limit processing and storage. |
| Field-map-free SyN correction | Rutherford’s code informed the choice. Check phase encoding, readout metadata, field maps and execution logs. The [ADNI MRI FAQ](https://adni.loni.usc.edu/help-faqs/faqs/) describes the absence of routine ADNI4 field maps. Never automatically assign diffusion reverse-encoding scans to BOLD. |
| XCP-D 26.2.0 aCompCor | Leone supports the processing sequence. The [XCP-D model](https://raw.githubusercontent.com/PennLINC/xcp_d/26.2.0/xcp_d/data/nuisance/acompcor.yml) supplies five WM and five CSF components, 12 motion terms and cosines. The pilot omitted global signal regression and ICA-AROMA. |
| FD above 0.5 mm, at most 30% censored, at least 240 seconds retained | The pilot adapted Rutherford’s motion criteria and shortened the 300-second minimum for five-minute ADNI4 scans. An independent audit checks both the post-dummy censor fraction and retained duration. XCP-D also enforces the time minimum. |
| 0.01–0.08 Hz Butterworth filter, order parameter 2, 6 mm smoothing | The pilot pins the [XCP-D LINC settings](https://xcp-d.readthedocs.io/en/26.2.0/workflows.html) and changes the default FD threshold from 0 to 0.5 mm. |
| Preserve acquisition TR | Handle temporal resolution per scan. Down’s downsampling to TR 3 s does not apply. |

[fMRIPrep](https://fmriprep.org/en/latest/) estimates motion and confounds, registers images and normalizes them. XCP-D performs the pilot’s nuisance regression, temporal filtering and smoothing.

## Review scope

The search prioritized author code, full articles and public institutional PDFs, PubMed and official ADNI MRI Core documentation. Queries included `ADNI3 fMRIPrep resting state preprocessing 2024 2025`, `ADNI4 resting state fMRI preprocessing fMRIPrep`, `ADNI4 functional connectivity 2025 2026 preprocessing` and `"Continuous-time causal distribution learning" "ADNI4"`. The review checked titles and PMIDs.

Baek et al. (2026), DOI 10.1002/hbm.70548, covered ADNI GO/2/3/4 structural T1w only. Some PMC requests returned reauthentication pages, and further XML retrieval was not completed. Treat indexed excerpts separately from full-text checks. The review establishes that Wang analyzed an ADNI4 cohort, leaving the pilot’s scientific validity for ADNI4 to be evaluated independently.
