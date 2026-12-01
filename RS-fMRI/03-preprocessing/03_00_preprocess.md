# 03.00 · Run fMRIPrep

MRIQC checks each verified BOLD–T1w pair from stage 02, and fMRIPrep writes preprocessed images, confounds and an HTML report to `$STUDY/03-imaging/results/<PTID>/<pair>/fmriprep/`.

```sh
python 03-preprocessing/03_00_preprocess.py "$STUDY" --bids "$STUDY/02-bids/rawdata"
```

<details>
<summary>Input paths</summary>

Pass the BIDS root recorded in the stage 02 receipt. [License and TemplateFlow setup](../support/docs/00_03_installation.md)

```text
$STUDY/02-bids/
├── binding/07.binding-receipt.json
└── rawdata/                                      ← --bids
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

[Script reference](03_12_script_reference.md) · [All stage 03 guides](README.md)
