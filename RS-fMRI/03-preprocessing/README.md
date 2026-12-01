# 03 · Preprocess with fMRIPrep

MRIQC checks each verified BOLD–T1w pair from stage 02. fMRIPrep writes preprocessed images, confounds and an HTML report. You can stop here.

From `RS-fMRI/` after [setup](../support/docs/00_04_setup.md), replace the quoted path with your study’s `02-bids/rawdata` folder.

```sh
.venv/bin/python 03-preprocessing/code/03_00_preprocess.py "/absolute/path/to/my ADNI study/02-bids/rawdata"
```

Find each pair’s outputs in `03-imaging/results/<PTID>/<pair>/fmriprep/` within your study.

<a id="input"></a>
<details>
<summary>Input paths</summary>

The stage 02 receipt records the BIDS dataset and verified pairs. [License and TemplateFlow setup](../support/docs/00_03_installation.md) · [Using an external BIDS dataset](../support/docs/00_04_setup.md#external-bids)

```text
study/02-bids/
├── binding/07.binding-receipt.json
└── rawdata/                                      ← input path
    ├── dataset_description.json
    └── sub-ADNI999S9999/ses-20200101/
        ├── anat/
        │   ├── sub-ADNI999S9999_ses-20200101_run-01_T1w.nii.gz
        │   └── sub-ADNI999S9999_ses-20200101_run-01_T1w.json
        └── func/
            ├── sub-ADNI999S9999_ses-20200101_task-rest_run-01_bold.nii.gz
            └── sub-ADNI999S9999_ses-20200101_task-rest_run-01_bold.json
```

The runner mounts one verified pair at `/data` read-only.

```text
/data/
├── dataset_description.json
└── sub-ADNI999S9999/ses-20200101/
    ├── anat/
    │   ├── sub-ADNI999S9999_ses-20200101_T1w.nii.gz
    │   └── sub-ADNI999S9999_ses-20200101_T1w.json
    └── func/
        ├── sub-ADNI999S9999_ses-20200101_task-rest_bold.nii.gz
        └── sub-ADNI999S9999_ses-20200101_task-rest_bold.json
```

</details>

<a id="processing-order"></a>
<details>
<summary>Processing order</summary>

```mermaid
flowchart TD
    A["Check resources and verify the BOLD–T1w pair"] --> B{"Eligible for preprocessing?"}
    B -->|No| C["Record the reason"]
    B -->|Yes| D["MRIQC · measure image quality"]
    D --> E["T1w · extract brain, segment tissue and reconstruct surfaces"]
    D --> F["BOLD · estimate motion and correct slice timing when available"]
    E --> G["Estimate SyN distortion correction and BOLD-to-T1w alignment"]
    F --> G
    G --> H["Resample BOLD to output spaces"]
    H --> I["Verify and publish images, confounds and reports"]
```

[fMRIPrep 25.2.7 methods](https://fmriprep.org/en/25.2.7/workflows.html)

</details>

[Code](code/) · [Script table](docs/03_12_script_reference.md) · [Stage guides](docs/)

We kept 03.12 and 03.14–03.15 unchanged and adapted 03.07–03.11 and 03.13 from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
