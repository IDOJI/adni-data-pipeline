# 🟥 ADNI Data Pipeline

[Set up your RS-fMRI study](RS-fMRI/support/docs/00_04_setup.md). Use stages 01–03 for preprocessing. Continue from 04 when you need denoised time series and functional connectivity.

## 🟩 RS-fMRI stages

| Stage | Task | Output |
|---|---|---|
| [01 · Select resting-state fMRI and T1-weighted scans](RS-fMRI/01-selection/README.md) | Pair resting BOLD and T1w images by identity, source QC and acquisition date. | Download list and reviewed EPI–T1 pairs |
| [02 · Convert DICOM scans to BIDS](RS-fMRI/02-bids/README.md) | Convert selected DICOMs into participant folders, organize the images as BIDS and verify the pairs. | `Original/` NIfTI/JSON pairs, BIDS images and binding receipt |
| [03 · Preprocess fMRI with fMRIPrep](RS-fMRI/03-preprocessing/README.md) | Run MRIQC and fMRIPrep on verified pairs. | Preprocessed images, confounds and reports |
| [04 · Denoise fMRI and compute connectivity with XCP-D](RS-fMRI/04-postprocessing/README.md) | Run XCP-D to denoise each eligible run and calculate connectivity. | Retained BOLD, regional measures and FC |
| [05 · Export analysis tables and connectivity matrices](RS-fMRI/05-export/README.md) | Extract tables and labelled matrices. | Data frames and ROI × ROI Pearson FC |
| [06 · Review scan quality and clinical eligibility](RS-fMRI/06-quality-control/README.md) | Review imaging quality and clinical eligibility. | Included, excluded and held scans |
| [07 · Harmonize connectivity across scanners with ComBat](RS-fMRI/07-harmonization/README.md) | Audit scanner groups and fit ComBat. | Original and adjusted connectivity |

[Genetic data (SNP)](SNP/README.md) · [Public example](RS-fMRI/support/reproducibility/00_07_run_examples.md) · [Methods](RS-fMRI/support/docs/00_01_protocol_index.md) · [Credits](RS-fMRI/support/NOTICE.md) · [Citation](RS-fMRI/support/pipeline/CITATION.cff) · [License](LICENSE)

## 🟩 How the RS-fMRI study folder grows

`ADNI_WORK_DIR` points to your existing data folder outside this repository. If your NIfTI and JSON files are already organized under `Original/`, choose its parent. For example, if you have `/data/ADNI/Original/`, set `ADNI_WORK_DIR="/data/ADNI"`. The folder can have any name.

Run each stage when you need its outputs. Stage 01 reads the ADNI collection and QC tables and creates `01-selection/`. With an existing `Original/`, you can go straight to stage 02 `convert`. It creates `$ADNI_WORK_DIR/02-bids/rawdata/` and skips stage 01. [Stage 02 instructions](RS-fMRI/02-bids/README.md#set-the-bids-path)

The trees follow one synthetic participant, `999_S_9999`, with a resting-state EPI scan (`I901`) and a T1 scan (`I902`) acquired on 2020-01-01. Each tree shows the relevant branch at that point. Names in angle brackets depend on the download or run.

### 01 · Select the Image IDs to download

Stage 01 matches the EPI and T1 collection entries to ADNI acquisition and quality records. It records the source QC outcome for each image, proposes EPI–T1 pairs and writes the Image ID list for the download. An image selected for QC review can still be held for preprocessing.

```text
$ADNI_WORK_DIR/
├── collections/                         # IDA collection exports
│   ├── EPI.csv
│   └── T1.csv
├── LONI_download/clindata/
│   ├── MRIQC.csv                        # ADNI acquisition records
│   └── …                                # Applicable Mayo, NFQ and other QC tables
└── 01-selection/
    ├── source-qc/image_qc.tsv
    └── images/
        ├── 05.pairing-review.csv
        ├── 07.run-manifest.json         # Selection receipt used in stage 02
        └── 09.download-candidates.txt
```

### 02 · Download and extract the DICOM series

Use `09.download-candidates.txt` in ADNI IDA to download the selected images. Extract the downloads under `LONI_download/sourcedata/`. You can keep each batch in its own folder. Stage 02 searches recursively for each selected Image ID and checks its participant and acquisition date against stage 01.

```text
$ADNI_WORK_DIR/LONI_download/sourcedata/
├── batch-a/ADNI/999_S_9999/Resting_State/2020-01-01/I901/
│   ├── <instance-1>.dcm
│   └── …
└── batch-b/999_S_9999/T1/2020-01-01/I902/
    ├── <instance-1>.dcm
    └── …
```

Pass a common download folder or a single participant folder with `original --dicom /path/to/download`. Keep the participant ID, scan date and Image ID directory names intact. [DICOM input layouts](RS-fMRI/02-bids/docs/02_04_convert_dicom.md#download-folders)

### 02 · Convert DICOM to participant folders with `original`

`dcm2niix` converts each verified series into one compressed NIfTI image and a JSON sidecar. Both filenames retain the participant ID, modality, acquisition date and ADNI Image ID. The audit lists which series converted and which need review.

```text
$ADNI_WORK_DIR/Original/
├── 999_S_9999/
│   ├── EPI/
│   │   ├── 999_S_9999_EPI_2020-01-01_I901.nii.gz
│   │   └── 999_S_9999_EPI_2020-01-01_I901.json
│   └── T1/
│       ├── 999_S_9999_T1_2020-01-01_I902.nii.gz
│       └── 999_S_9999_T1_2020-01-01_I902.json
└── sourcedata/conversion/
    ├── conversion-audit.tsv
    ├── conversion-hashes.csv
    └── series/
```

### 02 · Organize the images as BIDS with `convert`

If you already have the `Original/` layout above, start here. The command copies the NIfTI bytes, prepares the matching JSON and uses each scan's acquisition date for the BIDS session. EPI goes in `func/` and T1 in `anat/`. Repeat acquisitions on the same day receive run numbers in ascending Image ID order within each modality.

```text
$ADNI_WORK_DIR/02-bids/rawdata/
├── dataset_description.json
├── sub-ADNI999S9999/ses-20200101/
│   ├── func/
│   │   ├── sub-ADNI999S9999_ses-20200101_task-rest_run-01_bold.nii.gz
│   │   └── sub-ADNI999S9999_ses-20200101_task-rest_run-01_bold.json
│   ├── anat/
│   │   ├── sub-ADNI999S9999_ses-20200101_run-01_T1w.nii.gz
│   │   └── sub-ADNI999S9999_ses-20200101_run-01_T1w.json
│   └── sub-ADNI999S9999_ses-20200101_scans.tsv
└── sourcedata/conversion/
    ├── conversion-audit.tsv
    └── conversion-hashes.csv            # Maps each original Image ID to its BIDS path
```

### 02 · Verify the EPI–T1 pair with `bind`

This project's `bind` command carries forward the ADNI QC decisions from stage 01. It checks the selected participant, date, Image IDs and series UIDs against the BIDS files, conversion hashes and image headers. The execution manifest gives the readiness decision and any reason for holding the pair. Binding a standalone BIDS import also requires the reviewed selection and independent conversion evidence. [Pair verification guide](RS-fMRI/02-bids/docs/02_08_verify_image_pairs.md)

```text
$ADNI_WORK_DIR/02-bids/binding/
├── 02.image-validation.csv
├── 04.epi-execution-manifest.csv
├── 05.execution-plans.json
└── 07.binding-receipt.json              # Input to preprocessing
```

### 03 · Preprocess each verified pair

After a successful run, the pair folder contains MRIQC quality measures and fMRIPrep images, confounds and reports. Its name records the acquisition dates of both scans.

```text
$ADNI_WORK_DIR/03-imaging/
├── preprocessed-pairs.json
└── results/999_S_9999/EPI_20200101_MT1_20200101/
    ├── pair_metadata.json
    ├── mriqc/
    └── fmriprep/
```

### 04 · Denoise eligible runs with XCP-D

XCP-D uses the fMRIPrep outputs from the same pair folder. Each successful attempt has its own derivatives, including denoised BOLD, regional time series and connectivity.

```text
$ADNI_WORK_DIR/03-imaging/
├── processed-pairs.json
└── results/999_S_9999/EPI_20200101_MT1_20200101/
    └── s10/<config-id>/runs/<run>/attempt-<id>/derivatives/
```

### 05 · Export analysis tables

The default TSV export gives each pair a scan index. Each successful run has a labelled Pearson connectivity matrix for each exported atlas. Use `<run_dir>` from the scan index to find the matching matrix.

```text
$ADNI_WORK_DIR/03-imaging/analysis/<config-id>/tsv/999_S_9999/EPI_20200101_MT1_20200101/
├── scans.tsv
└── <run_dir>/atlas-<atlas>/
    ├── roi_timeseries.tsv
    └── fc.tsv
```

### 06 · Review cohort quality and clinical eligibility

Review the cohort quality flags and finalize the imaging decisions. The clinical step links eligible scans to clinical assessments and records which sessions are retained, held or excluded.

```text
$ADNI_WORK_DIR/03-imaging/
├── cohort-iqms/all_IQMs_with_QC_flags_clean.tsv
├── postprocessing/<config-id>/finalizations/<id>/final_qc_master.tsv
├── finalization.json                    # Points to the finalized imaging QC table
├── clinical/
└── inclusion/inclusion_audit.tsv
```

### 07 · Harmonize connectivity across scanner groups

The audit uses the reviewed cohort and scanner labels. After the scanner groups pass review, the ComBat fit writes the original and adjusted connectivity values for the cohort.

```text
$ADNI_WORK_DIR/
├── review/scanners.tsv                  # Reviewed scanner labels
└── 04-harmonization/
    ├── audit/
    │   ├── decisions.tsv
    │   └── batch_design.tsv
    └── fit/fc.npz
```
