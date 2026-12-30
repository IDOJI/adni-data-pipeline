# 🟥 ADNI SNP Processing

Process ADNI genotyping arrays with the pinned [GWAS_QC code](01_upstream/GWAS_QC). The workflow adapts [Eissman et al. (2024), Methods 2.4](https://doi.org/10.1002/alz.13507). [Known differences](06_docs/methods.md#known-code-differences)

## 🟩 Start here

For a first run, follow the [synthetic walkthrough](07_toy/README.md). Its offline imputation data and supplied ancestry group let you check local outputs without submitting a TOPMed job. The example reports heterozygosity. The paper-specific exclusion rule still needs validation. [Validation scope](06_docs/validation.md)

For an existing clone, initialize the pinned SNP submodule **from the repository root**. The imaging workflow runs independently.

```sh
git submodule update --init -- SNP/01_upstream/GWAS_QC &&
cd SNP &&
python3 04_workflow/snp.py doctor
```

## 🟩 Input

Prepare PLINK BED/BIM/FAM files per batch, sex metadata and the reference files listed in [installation and inputs](06_docs/installation.md#inputs). Use a [separate workflow for chromosome X](06_docs/chromosome_x.md).

<a id="run"></a>

## 🟩 Run 💝

For ADNI data, [configure your runtime and paths](06_docs/installation.md#1-configure-paths). Verify the array and genome build for each delivery, including ADNI4. Process batches separately through post-imputation QC. A command plan only previews the commands.

| Stage | Run | Handoff |
|---|---|---|
| Pre-imputation QC | [Run for each batch](06_docs/installation.md#2-run-pre-imputation-qc) | Reviewed genotype files |
| TOPMed r3 imputation | [Submit jobs and save server records](06_docs/installation.md#3-complete-hosted-imputation) | Dosage VCFs per batch and job reports |
| Post-imputation QC | [Run part 1](06_docs/installation.md#4-run-post-imputation-part-1) and [part 2](06_docs/installation.md#5-run-post-imputation-part-2) | Reviewed ancestry-specific genotype files |
| Array merging and final QC | [Check TOPMed records](06_docs/installation.md#record-topmed-jobs) and [merge with PLINK](06_docs/merging.md) | Merged genotypes and reviewed sample lists |

## 🟩 Results

Keep the merged PLINK files, final sample exclusions, relatedness checks and ancestry PCs in your private output folder. [Final QC](06_docs/merging.md#4-final-qc)

## 🟩 Find files

| Folder | Contents |
|---|---|
| [`01_upstream/`](01_upstream/GWAS_QC) | Pinned upstream QC code |
| [`02_custom/`](02_custom/README.md) | Local variant compatibility check |
| [`03_config/`](03_config/) · [`04_workflow/`](04_workflow/) | Example settings and stage runner |
| [`05_tests/`](05_tests/) · [`06_docs/`](06_docs/) | Tests, methods and execution guides |
| [`07_toy/`](07_toy/README.md) | Synthetic input and output comparison |

[Workflow diagram](06_docs/README.md#workflow) · [Validation](06_docs/validation.md) · [Credits](NOTICE.md) · [Repository instructions](<Repository instructions.md>)
