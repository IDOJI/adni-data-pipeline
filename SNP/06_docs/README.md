# 🟥 SNP processing guides

## 🟩 Documents

| Document | Contents |
|---|---|
| [chromosome_x.md](chromosome_x.md) | X-chromosome QC before and after imputation, including alignment with the final autosomal sample. |
| [installation.md](installation.md) | Required software and inputs, per-batch commands and TOPMed job records. |
| [merging.md](merging.md) | Duplicate participant checks, allele compatibility, PLINK array merging and final QC. |
| [methods.md](methods.md) | Published QC criteria and how the pinned scripts and local pipeline implement them. |
| [validation.md](validation.md) | How to run the tests, what the synthetic workflow verified and which cohort checks remain. |

<a id="workflow"></a>

## 🟩 Workflow

[![Genotyping batches pass through quality control, TOPMed imputation, PLINK merging, relatedness checks and ancestry PCA.](../../.github/diagrams/snp_workflow.png)](../../.github/diagrams/snp_workflow.png)

[Mermaid source](../../.github/diagrams/snp_workflow.mmd)
