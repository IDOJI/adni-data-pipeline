# Historical source references

The maintained executable pipeline is [../pipeline](../pipeline/README.md). This directory contains source-history references only; it is not a second execution tree.

- [Original protocol README](original_protocol_README.md): verbatim documentation from the imported statMINDlab baseline. Its relative links describe the original repository, not this layout.
- [Notebook sources](notebook_sources/README.md): five output-free reference notebooks.
- [Local Mac references](local_mac_reference/README.md): historical source/test variants.
- [S10 references](s10_local_reference/README.md): the former standalone postprocessing implementation.

Import hashes and original commit metadata remain in `../03_config/`. See [source integration](../docs/00_12_source_integration.md) and [NOTICE](../NOTICE.md) for attribution and excluded private artifacts. These references do not participate in the current fixed-seed defaults.

## Original statMIND workflow

```mermaid
%%{init: {'themeVariables': { 'fontSize': '22px' }}}%%
flowchart TB
  %% Config and global inputs
  CFG["config/config_adni.yaml (single source of truth)"]
  RAW_ZIPS["Raw ADNI zips (LONI downloads)"]

  %% Steps 1-2: access and download
  S1["Step 1: Account & Access (s1_setup_account)"]
  S2["Step 2: Build & Download Collection (s2_download)"]

  %% Step 3: organize DICOMs
  S3["Step 3: Unzip & Organize DICOMs (s3_organize)"]

  %% Step 4: Clinica
  S4["Step 4: Clinica DICOM→NIfTI+BIDS (s4_clinica)"]

  %% Step 4b: repair Philips SliceTiming
  S4B["Step 4b: Insert Philips SliceTiming (s4b_slice_timing)"]

  %% Step 5: Post-Clinica QC (mastersheet + heuristics)
  S5a["Step 5a: Create mastersheet create_mastersheet/main.py"]
  S5b["Step 5b: Run heuristics create_report/run_session_heuristics.py"]

  %% Step 6-7: MRIQC and fMRIPrep
  S6["Step 6: MRIQC (s6_mriqc/adni_mriqc.slurm)"]
  S7["Step 7: fMRIPrep (s7_fmriprep/run_fmriprep_bids_filter_array_all.sh)"]

  %% Step 8: Final QC
  S8["Step 8: Final QC (s8_final_qc scripts)"]

  %% Step 9: merge with clinical data (downstream)
  S9["Step 9: Merge with clinical data (s9_clinical_imaging_merge)"]

  %% Data nodes
  RAW_DICOM["Unzipped DICOM tree"]
  BIDS["Clinica BIDS dataset (paths.clinica_bids_dir)"]
  ADNI_META["ADNI fMRI metadata (MAYOADIRL_MRI_FMRI_NFQ csv)"]
  ANCHOR["anchor_plus_dicom_nifti_struct.csv (Step 5 mastersheet)"]
  HEUR_SESS["final_heuristics.tsv (qc.heuristics_final_table) (session-level)"]
  HEUR_SUBJ["post_Clinica.csv (paths.fmriprep_heuristics_csv) (subject-level)"]
  MRIQC_DERIV["MRIQC derivatives (paths.mriqc_output_dir)"]
  FMRIPREP_DERIV["fMRIPrep derivatives (paths.fmriprep_output_dir)"]
  FINAL_INCLUDED["included_sessions.tsv (qc.final_inclusion_table)"]
  ADNI_CLIN["ADNI clinical tables (ADAS/MMSE/CDR/MoCA/DXSUM)"]
  MERGED["merged_sessions.csv + swimlane/gap figures"]

  %% High-level step flow
  S1 --> S2
  S2 --> RAW_ZIPS
  RAW_ZIPS --> S3 --> RAW_DICOM
  RAW_DICOM --> S4 --> BIDS
  BIDS --> S4B --> S5a --> ANCHOR
  ADNI_META --> S4B
  ANCHOR --> S5b
  S5b --> HEUR_SESS
  S5b --> HEUR_SUBJ
  HEUR_SESS --> S6 --> MRIQC_DERIV
  HEUR_SUBJ --> S7 --> FMRIPREP_DERIV
  MRIQC_DERIV --> S8
  FMRIPREP_DERIV --> S8 --> FINAL_INCLUDED
  FINAL_INCLUDED --> S9
  ADNI_CLIN --> S9 --> MERGED

  %% Config-driven edges (dashed, unlabeled for clarity)
  CFG -.-> S3
  CFG -.-> S4
  CFG -.-> S4B
  CFG -.-> S5a
  CFG -.-> S6
  CFG -.-> S7
  CFG -.-> S8

  classDef input fill:#C9E5FF,stroke:#356B9A,color:#15334D,stroke-width:2px
  classDef process fill:#E6D8FA,stroke:#76549B,color:#39234D,stroke-width:2px
  classDef review fill:#FFE1A3,stroke:#8A6019,color:#472F08,stroke-width:2px
  classDef output fill:#ABE5CF,stroke:#2A745E,color:#123E32,stroke-width:2px
  class CFG,RAW_ZIPS,ADNI_META,ADNI_CLIN input
  class S1,S2,S3,S4,S4B,S5a,S7,S9 process
  class S5b,S6,S8 review
  class RAW_DICOM,BIDS,ANCHOR,HEUR_SESS,HEUR_SUBJ,MRIQC_DERIV,FMRIPREP_DERIV,FINAL_INCLUDED,MERGED output
```
