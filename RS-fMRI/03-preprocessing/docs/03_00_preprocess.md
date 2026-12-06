# 03.00 · Preprocess fMRI with fMRIPrep

[Run preprocessing and find the results](../README.md#run).

<a id="input"></a><a id="input-paths"></a>

## 🟩 Input paths

### 🟨 Raw BIDS input

Stage 02 records the exact files and their individual acquisition dates in the binding receipt. For the synthetic pair below, EPI I901 was acquired on January 1 and T1 I902 on January 4. Both files belong to one session in the raw BIDS dataset. [License and TemplateFlow setup](../../support/docs/00_03_installation.md) · [External BIDS](../../support/docs/00_04_setup.md#external-bids)

```text
study/
├── 02-bids/binding/07.binding-receipt.json
├── metadata/bids_session_mapping.tsv
└── bids/sub-999S9999/ses-EPII901T1I902/
    ├── anat/sub-999S9999_ses-EPII901T1I902_T1w.{nii.gz,json}
    └── func/sub-999S9999_ses-EPII901T1I902_task-rest_bold.{nii.gz,json}
```

### 🟨 Processing one verified pair

The runner mounts an isolated read-only copy of the four verified files at `/data`. The subject and session retain their raw BIDS labels. MRIQC and fMRIPrep use the selected T1, including when other sessions from the same participant use a different T1. After validation, functional derivatives appear under `derivatives/fmriprep/sub-999S9999/ses-EPII901T1I902/func/`. Historical bindings use the execution scheme recorded with their own runtime.

The imported Step 5 intake code also puts the execution label (for example, `EPII901T1I902`) in its internal `VISCODE` column to group processing jobs. Its `identity_map.tsv` retains the historical wording “BIDS date session” for that column. For clinical joins, use the EPI Image ID and its acquisition date in `metadata/bids_session_mapping.tsv` and the ADNI visit evidence from stage 01. A clinical visit code such as `bl` or `m24` comes from the study records.

The sessionwise fMRIPrep profile stores each T1 reconstruction in `sub-<subject>/ses-<pair>/anat/` and its FreeSurfer subject in `sourcedata/freesurfer/sub-<subject>_ses-<pair>/` within the derivative dataset. The participant HTML index links to the original report for each pair, including the figures from that execution. [fMRIPrep 25.2.7 processing workflow](https://github.com/nipreps/fmriprep/blob/25.2.7/fmriprep/workflows/base.py)

<a id="processing-order"></a>

## 🟩 Processing order

[![MRIQC checks each eligible pair. fMRIPrep processes T1w and BOLD images, aligns them and publishes the verified outputs.](../../../.github/diagrams/03_00_preprocessing.png)](../../../.github/diagrams/03_00_preprocessing.png)

[Mermaid source](../../../.github/diagrams/03_00_preprocessing.mmd)

[fMRIPrep 25.2.7 methods](https://fmriprep.org/en/25.2.7/workflows.html) · [NiPreps source](https://github.com/nipreps/fmriprep/tree/25.2.7)
