# 🟥 ADNI Data Pipeline

## 🟩 Overview

Choose [resting-state fMRI and T1w](RS-fMRI/README.md) to trace each functional scan from its ADNI Image ID to a connectivity matrix and review decision. Choose [SNP processing](SNP/README.md) to check genotyping arrays, coordinate imputation and merge reviewed batches. Each workflow runs independently.

[Try synthetic data](#quick-start) · [Use your own data](#choose-your-starting-point) · [Check the evidence](#validation-and-benchmarks)

## 🟩 Pipeline at a Glance

[![The imaging workflow selects and verifies scan pairs, then processes them for export and review. The independent SNP workflow reviews each batch before merging.](.github/diagrams/00_pipeline_glance.png)](.github/diagrams/00_pipeline_glance.png)

[Mermaid source](.github/diagrams/00_pipeline_glance.mmd) · [Chromosome X follows a separate route](SNP/06_docs/chromosome_x.md)

<a id="quick-start"></a>

## 🟩 Quick Start

Try scan pairing with synthetic data. You need Git and Python 3.11 or 3.12 on macOS, Linux or WSL 2. This example runs without an ADNI account, Docker or a FreeSurfer license.

From a new terminal, clone the repository once. For an existing checkout, [activate its Python environment](RS-fMRI/support/docs/00_03_installation.md#install-the-python-environment) and skip to the second block.

```sh
git clone https://github.com/IDOJI/adni-data-pipeline.git "$HOME/adni-data-pipeline" &&
cd "$HOME/adni-data-pipeline/RS-fMRI" &&
python3 -m venv .venv &&
. .venv/bin/activate &&
python support/00_00_setup.py &&
python -m pip install -r requirements.txt -r 08-harmonization/code/fc_harmonization/requirements.txt &&
python support/workflow/00_03_inspect_pipeline.py doctor
```

Run in `RS-fMRI/` with the environment active. Each run uses a new folder outside the checkout.

```sh
TOY_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/adni-pairing.XXXXXX")/run"
python support/reproducibility/00_24_run_pairing_example.py --root "$TOY_ROOT"
```

Expect `PASS` in `$TOY_ROOT/verification.json`. Two pairs pass image verification and one tie stays on hold. No scan has undergone preprocessing or clinical review. [Inspect the three decisions](RS-fMRI/support/reproducibility/00_07_run_examples.md#offline-image-id-pairing-example) · [Try the SNP example](SNP/07_toy/README.md)

<a id="choose-your-starting-point"></a><a id="choose-a-workflow"></a>

## 🟩 Choose Your Starting Point

| What you have | Where to start |
|---|---|
| No ADNI data | [Synthetic checks or bundled OpenNeuro images](RS-fMRI/support/reproducibility/00_07_run_examples.md) |
| ADNI collections and source quality tables | [Set up a private study](RS-fMRI/support/docs/00_04_setup.md), then [select scans](RS-fMRI/01-selection/README.md) |
| Selected DICOMs | [Step 2](RS-fMRI/02-dicom-to-nifti/README.md) with the Step 1 selection |
| Participant NIfTI/JSON folders | [Step 3](RS-fMRI/03-bids/README.md) with the Step 1 mapping |
| An existing ADNI BIDS dataset | [Verify the pairs](RS-fMRI/03-bids/README.md#verify-the-boldt1w-pairs) with the selection and conversion evidence |
| A study processed here | [Find the last verified output](RS-fMRI/support/docs/00_18_study_folder_by_stage.md) |
| PLINK genotypes | [Initialize the SNP module and check each batch](SNP/06_docs/installation.md) |

## 🟩 Run the Pipeline

- **Imaging** — Follow the [eight study steps](RS-fMRI/README.md#steps-and-commands). Stop after Step 4 for fMRIPrep derivatives. Step 5 computes functional connectivity (FC). Step 6 exports matrices. Complete Step 7 before deciding which scans to analyze. Step 8 is optional for cross-sectional scanner harmonization.
- **Genetics** — Follow the [SNP workflow](SNP/README.md). Review each batch and submit imputation jobs to TOPMed separately. Keep genotype files, server records, scans, clinical tables, licenses and results outside this repository.

### Pack, verify and merge RS-fMRI studies

These optional commands keep the eight study steps unchanged. From the repository root, use a quiet source study and new output directories outside the checkout. Keep the ZIPs private. They contain participant data and are unencrypted.

```sh
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
ARCHIVE_DIR="${ARCHIVE_DIR:-$HOME/adni-archives/site-a}"
COHORT_DIR="${COHORT_DIR:-$HOME/adni-cohort}"
PYTHON="$PWD/RS-fMRI/.venv/bin/python"
ARCHIVE="$PWD/RS-fMRI/support/workflow/00_26_archive.py"

"$PYTHON" "$ARCHIVE" pack "$ADNI_WORK_DIR" --output "$ARCHIVE_DIR"
"$PYTHON" "$ARCHIVE" verify "$ARCHIVE_DIR"
"$PYTHON" "$ARCHIVE" merge "$ARCHIVE_DIR" --output "$COHORT_DIR"
```

For multiple computers, copy each complete archive directory and pass all directories to one `merge` command. [Multiple sites, legacy runtimes and Step 7 eligibility](RS-fMRI/README.md#archive-commands)

<a id="how-the-rs-fmri-study-folder-grows"></a>

## 🟩 Example Outputs

| Question | Where to look |
|---|---|
| Which BOLD and T1w scans belong together? | [Session mapping with both Image IDs and dates](RS-fMRI/support/docs/00_18_study_folder_by_stage.md#stage-01) |
| Where is each run’s connectivity matrix? | [Follow `scans.tsv` to `fc.tsv`](RS-fMRI/06-export/README.md#results) |
| Why is a scan on hold? | [Review decisions](RS-fMRI/07-quality-control/README.md#results) and [error workbook](RS-fMRI/support/docs/00_04_setup.md#error-workbook) |
| Did the synthetic SNP run match the reference? | [Compare genotype and decision signatures](SNP/07_toy/README.md#verify) |

<a id="validation-and-benchmarks"></a>

## 🟩 Validation and Benchmarks

[Synthetic imaging checks](RS-fMRI/support/docs/00_10_validation.md) test software behavior. The [public imaging example](RS-fMRI/support/reproducibility/00_07_run_examples.md#real-public-image-example) exercises a separate dataset.

**How much does the T1w date matter?** The [ADNI pairing study](RS-fMRI/support/docs/00_19_pairing_study.md) compares selection windows and evaluates the same BOLD acquisition with two anatomical references. Use the [study commands](RS-fMRI/support/workflow/00_25_pairing_study.py) to examine sample retention, registration and FC. Real-cohort results are still needed.

Try the selection comparison in the same terminal after Quick Start.

```sh
python support/workflow/00_25_pairing_study.py compare-pairing "$TOY_ROOT" --out "$TOY_ROOT-windows"
cat "$TOY_ROOT-windows/policy_counts.tsv"
```

In this synthetic example, the same-day rule selects one BOLD scan. A 90-day window selects two scans from the same person. The extra scan adds a second acquisition date for that participant.

The [SNP validation record](SNP/06_docs/validation.md) covers synthetic inputs with offline imputation. Hosted imputation, ancestry inference and the paper-specific heterozygosity exclusion require separate validation.

<a id="local-verification"></a>

**Local verification for contributors**

Install Git, Python 3, `uv` and `dcm2niix` on macOS or Linux x86_64. On Apple Silicon the pinned PLINK binary requires Rosetta. From the repository root, initialize the SNP source once, then run the checks.

```sh
git submodule update --init -- SNP/01_upstream/GWAS_QC
python3 tools/verify_local.py
```

The [local runner](tools/verify_local.py) checks SNP on Python 3.10 and 3.12 and RS-fMRI on 3.11 and 3.12. It creates temporary environments, runs both diagnostics and test suites, reproduces the synthetic SNP example and checks the original imaging utilities. It uses no private study inputs. Python runtimes, packages and the pinned PLINK ZIP may be downloaded. Set `PLINK_ARCHIVE` to reuse a local copy of the ZIP.

Codex runs these checks after code changes. Commits, pushes and pull requests do not start GitHub Actions.

<a id="reference"></a>

## 🟩 Methods and Citation

Cite [ADNI Data Pipeline](CITATION.cff) with the commit you used. Credit the [original statMIND protocol](RS-fMRI/support/pipeline/CITATION.cff) and [SNP sources](SNP/NOTICE.md) separately where applicable.

[Methods](RS-fMRI/support/docs/00_01_protocol_index.md) · [Imaging references](RS-fMRI+T1/readme.md#references) · [Modifications and credits](RS-fMRI/support/NOTICE.md) · [Release notes](CHANGELOG.md) · [License](LICENSE)
