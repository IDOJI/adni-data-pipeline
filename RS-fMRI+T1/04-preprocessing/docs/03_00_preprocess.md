# 03.00 · Preprocess fMRI with fMRIPrep

[Run preprocessing and find the results](../README.md#run).

<a id="input"></a><a id="input-paths"></a>

## 🟩 Input paths

### 🟨 Choose the verified pair list

Use the study folder alone. A successful `bind` records the receipt in `02-bids/current.json`. A fresh conversion must be bound before use. A resumed study keeps the receipt recorded in `03-imaging/cohort.json`.

If no active record exists and several receipts are present, append `--binding "/path/to/07.binding-receipt.json"`. An optional `--bids` path must match the receipt. Use a fresh study for a different cohort.

### 🟨 Raw BIDS input

The runner uses the BOLD JSON verified at binding. A missing or invalid `PhaseEncodingDirection` removes that pair from the Step 4 execution plan. Check `metadata/pipeline_errors.xlsx` for the `Skipped` entry and both Image IDs. To [request Mayo recovery](../../03-bids/docs/02_00_prepare_bids.md#restore-a-missing-phase-encoding-direction), run a fresh Step 3 conversion and bind it. Editing a bound sidecar invalidates its recorded hash.

Step 3 records the exact files and their acquisition dates in `02-bids/binding/07.binding-receipt.json` under the study folder. For the synthetic pair below, EPI I901 was acquired on January 1 and T1 I902 on January 4. Both files belong to one session in the raw BIDS dataset. [License and TemplateFlow setup](../../00-installation/README.md) · [Verify existing BIDS](../../03-bids/docs/02_08_verify_image_pairs.md)

```text
bids/
└── sub-999S9999/ses-EPII901T1I902/
    ├── anat/sub-999S9999_ses-EPII901T1I902_T1w.{nii.gz,json}
    └── func/sub-999S9999_ses-EPII901T1I902_task-rest_bold.{nii.gz,json}
```

### 🟨 Processing one verified pair

The runner mounts an isolated read-only copy of the four verified files at `/data`. The subject and session retain their raw BIDS labels. MRIQC and fMRIPrep use the selected T1, including when other sessions from the same participant use a different T1. After validation, functional derivatives appear under `derivatives/fmriprep/sub-999S9999/ses-EPII901T1I902/func/`. Historical bindings use the execution scheme recorded with their own runtime.

The imported Step 5 intake code also puts the execution label (for example, `EPII901T1I902`) in its internal `VISCODE` column to group processing jobs. Its `identity_map.tsv` retains the historical wording “BIDS date session” for that column. For clinical joins, use the EPI Image ID and its acquisition date in `metadata/bids_session_mapping.tsv` and the ADNI visit evidence from Step 1. A clinical visit code such as `bl` or `m24` comes from the study records.

The sessionwise fMRIPrep profile stores each T1 reconstruction in `sub-<subject>/ses-<pair>/anat/` and its FreeSurfer subject in `sourcedata/freesurfer/sub-<subject>_ses-<pair>/` within the derivative dataset. The participant HTML index links to the original report for each pair, including the figures from that execution. [fMRIPrep 25.2.7 processing workflow](https://github.com/nipreps/fmriprep/blob/25.2.7/fmriprep/workflows/base.py)

<a id="processing-order"></a>

## 🟩 Processing order

Use `--dry-run` to inspect `cpu_limits`, `cpus_per_job` and `concurrent_jobs`. New automatic studies divide all available CPU slots equally among workers. The first acquisition calibrates memory and disk use. System, Docker, Slurm and explicit limits remain effective. Fixed-seed jobs use `--nprocs` for parallel processes and one OpenMP thread per process. The saved allocation governs resumed jobs.

[![MRIQC checks each eligible pair. fMRIPrep processes T1w and BOLD images, aligns them and publishes the verified outputs.](../../../.github/diagrams/03_00_preprocessing.png)](../../../.github/diagrams/03_00_preprocessing.png)

[Mermaid source](../../../.github/diagrams/03_00_preprocessing.mmd)

[fMRIPrep 25.2.7 methods](https://fmriprep.org/en/25.2.7/workflows.html) · [NiPreps source](https://github.com/nipreps/fmriprep/tree/25.2.7)

<a id="cleanup-work"></a>

## 🟩 Optional session cleanup

With [`--cleanup-work`](../README.md#cleanup-work), each worker checks both execution records and compares its published MRIQC and fMRIPrep files with the runtime outputs before freeing space. This happens while the worker holds the session lock, before the full cohort finishes. The cohort receipt and image QC follow separately.

For Image ID sessions the worker removes only `work/mriqc/<revision>/sub-<subject>/ses-<pair>/` and `work/fmriprep/<revision>/sub-<subject>/ses-<pair>/`. Older bindings use the equivalent paths under the case’s `pair/processing/work/`. The worker checks both cache signatures against the recorded commands and inputs. A redirected directory, an unverified cache or a derivative linked to that work prevents cleanup. Check the terminal for each removed path or a cleanup warning.

Keep `03-imaging/` and `derivatives/fmriprep/` for Step 5, which creates its own work directory. To reuse the preprocessing caches or include them in an archive, omit the flag.
