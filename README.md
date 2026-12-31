# 🟥 ADNI Data Pipeline

## 🟩 Overview

**CoNISM (Computational Neuroimaging and Statistical Modeling)** curated and adapted this ADNI pipeline.

Choose [resting-state fMRI and T1w](RS-fMRI+T1/README.md) to trace each functional scan from its ADNI Image ID to a connectivity matrix and review decision. Choose [SNP processing](SNP/README.md) to check genotyping arrays, coordinate imputation and merge reviewed batches. Each workflow runs independently.

[Quick start](#quick-start) · [Use your own data](#choose-your-starting-point) · [Check the evidence](#validation-and-benchmarks)

## 🟩 Pipeline at a Glance

[![The imaging workflow selects and verifies scan pairs, then processes them for cohort review and export. The independent SNP workflow reviews each batch before merging.](.github/diagrams/00_pipeline_glance.png)](.github/diagrams/00_pipeline_glance.png)

[Mermaid source](.github/diagrams/00_pipeline_glance.mmd) · [Chromosome X follows a separate route](SNP/06_docs/chromosome_x.md)

<a id="quick-start"></a>

## 🟩 Quick Start

For imaging, [install the pipeline](RS-fMRI+T1/🔴00-installation/README.md) and [select BOLD and T1w scans](RS-fMRI+T1/🔴01-selection/README.md).

[Try the SNP example](SNP/07_toy/README.md)

<a id="choose-your-starting-point"></a><a id="choose-a-workflow"></a>

## 🟩 Choose Your Starting Point

| What you have | Where to start |
|---|---|
| ADNI collections and source quality tables | [Set up a private study](RS-fMRI+T1/🔴00-installation/docs/00_01_environment.md#run), then [select scans](RS-fMRI+T1/🔴01-selection/README.md) |
| Selected DICOMs | [Step 2](RS-fMRI+T1/🔴02-dicom-to-nifti/README.md) with the Step 1 selection |
| Participant NIfTI/JSON folders | [Step 3](RS-fMRI+T1/🔴03-bids/README.md) with the Step 2 folder |
| An existing ADNI BIDS dataset | [Prepare inputs in Step 4A](RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/a-preparation/docs/02_08_verify_image_pairs.md#bind-an-existing-dataset) with the selection and conversion evidence |
| A study processed here | [Find the last verified output](RS-fMRI+T1/support/docs/00_18_study_folder_by_stage.md) |
| PLINK genotypes | [Initialize the SNP module and check each batch](SNP/06_docs/installation.md) |

## 🟩 Run the Pipeline

- **Imaging** — Follow [Steps 0–9](RS-fMRI+T1/README.md#steps-and-commands) in a private study folder. Back up each participant with [Step 6](RS-fMRI+T1/🔴06-archive-merge/README.md) and combine selected ZIPs in a separate analysis workspace for Steps 7–9.
- **Genetics** — Follow the [SNP workflow](SNP/README.md). Review each batch and submit imputation jobs to TOPMed separately. Keep genotype files, server records, scans, clinical tables, licenses and results outside this repository.

[Pack, verify and merge participant archives](RS-fMRI+T1/🔴06-archive-merge/docs/06_00_archive.md)

## 🟩 Example Outputs

| Question | Where to look |
|---|---|
| Did the synthetic SNP run match the reference? | [Compare genotype and decision signatures](SNP/07_toy/README.md#verify) |

<a id="validation-and-benchmarks"></a>

## 🟩 Validation and Benchmarks

The [SNP validation record](SNP/06_docs/validation.md) covers synthetic inputs with offline imputation. Hosted imputation, ancestry inference and the paper-specific heterozygosity exclusion require separate validation.

<a id="local-verification"></a>

**Local verification for contributors**

Install Git, Python 3, `uv` and `dcm2niix` on macOS or Linux x86_64. On Apple Silicon the pinned PLINK binary requires Rosetta. From the repository root, initialize the SNP source once, then run the checks.

```sh
git submodule update --init -- SNP/01_upstream/GWAS_QC
python3 tools/verify_local.py
```

The [local runner](tools/verify_local.py) checks SNP on Python 3.10 and 3.12. It creates temporary environments, runs diagnostics and tests, and reproduces the synthetic SNP example. It uses no private study inputs. Python runtimes, packages and the pinned PLINK ZIP may be downloaded. Set `PLINK_ARCHIVE` to reuse a local copy of the ZIP.

Codex runs these checks after code changes. Commits, pushes and pull requests do not start GitHub Actions.

<a id="reference"></a>

## 🟩 Methods and Citation

Cite [ADNI Data Pipeline](CITATION.cff) with the commit you used. Credit the [original statMIND protocol](RS-fMRI+T1/support/pipeline/CITATION.cff) and [SNP sources](SNP/NOTICE.md) separately where applicable.

[Methods](RS-fMRI+T1/support/docs/00_01_protocol_index.md) · [Imaging references](RS-fMRI+T1/README.md#references) · [Modifications and credits](RS-fMRI+T1/support/NOTICE.md) · [Release notes](CHANGELOG.md) · [License](LICENSE)
