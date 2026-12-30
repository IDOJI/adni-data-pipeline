# 🟥 Study folder by stage

[Set up your study](../../🔴00-installation/README.md#run) · [Stage commands](../../README.md#steps-and-commands)

Each **Run** block sets `ADNI_WORK_DIR` to the private study and `STEP_NAME` to a folder directly inside it. For Step 3, enter the full paths to the repository in `REPO` and the study in `ADNI_WORK_DIR`. Where a command uses `BASE_DIR`, set it to the parent of `adni-data-pipeline/` and `adni-work/`. Choose a name before the first run. Keep it when resuming and leave the saved folders in place.

`metadata/step-folders.json` records the chosen folder names. [Step 2](../../🔴02-dicom-to-nifti/README.md#run) and [Step 3](../../🔴03-bids/README.md#run) record verified outputs in `metadata/nifti.json` and `metadata/current.json`. Later commands read these records. For an earlier study with existing outputs, omit `--step-dir` to resume its recorded layout.

[Step 0](../../🔴00-installation/README.md) keeps the Python environment in the checkout and saves a report for each checked revision under `Step00/`. The examples below use the default folder names.

The trees follow the synthetic participant `999_S_9999`. EPI I901 was acquired on 2020-01-01 and T1 I902 on 2020-01-04. Their mapping row has `interval_days=3`.

<a id="stage-01"></a>

## 🟩 Step 1 · Select the Image IDs to download

Step 1 matches the EPI and T1 collection entries to ADNI acquisition and quality records. It writes one approved row per EPI with a unique, QC-qualified anatomical reference. Unresolved candidates stay in the review table. The IDA download list contains each approved Image ID once.

```text
$ADNI_WORK_DIR/
├── collections/                         # IDA collection exports
│   ├── EPI.csv
│   └── T1.csv
├── LONI_download/clindata/
│   ├── MRIQC.csv                        # ADNI acquisition records
│   └── …                                # Applicable Mayo, NFQ and other QC tables
├── metadata/
│   ├── step-folders.json
│   ├── selected_subject_list.csv
│   └── bids_session_mapping.tsv
└── Step01/
    ├── source-qc/image_qc.tsv
    └── images/
        ├── 05.pairing-review.csv
        ├── 07.run-manifest.json         # Selection receipt for Steps 2 and 4A
        └── 09.download-candidates.txt
```

<a id="stage-02"></a>

## 🟩 Step 2 · Convert DICOM scans to NIfTI

### 🟨 Download and extract DICOM series

Use `09.download-candidates.txt` in ADNI IDA to download the selected images. Extract the downloads under `LONI_download/sourcedata/`. You can keep each batch in its own folder. The Step 2 command searches recursively for each selected Image ID and checks its participant and acquisition date against Step 1.

```text
$ADNI_WORK_DIR/LONI_download/sourcedata/
├── batch-a/ADNI/999_S_9999/Resting_State/2020-01-01/I901/
│   ├── <instance-1>.dcm
│   └── …
└── batch-b/999_S_9999/T1/2020-01-04/I902/
    ├── <instance-1>.dcm
    └── …
```

Pass a common download folder or a single participant folder with `--dicom /path/to/download`. Keep the participant ID, scan date and Image ID directory names intact. [DICOM input layouts](../../🔴01-selection/README.md#output)

### 🟨 Convert DICOM to participant folders

`dcm2niix` converts each verified series into one compressed NIfTI image and a JSON sidecar. Both filenames retain the participant ID, modality, acquisition date and ADNI Image ID. The audit lists which series converted and which need review.

```text
$ADNI_WORK_DIR/Step02/
├── 999_S_9999/
│   ├── EPI/
│   │   ├── 999_S_9999_EPI_2020-01-01_I901.nii.gz
│   │   └── 999_S_9999_EPI_2020-01-01_I901.json
│   └── T1/
│       ├── 999_S_9999_T1_2020-01-04_I902.nii.gz
│       └── 999_S_9999_T1_2020-01-04_I902.json
└── sourcedata/conversion/
    ├── conversion-audit.tsv
    ├── conversion-hashes.csv
    └── series/
```

<a id="stage-03"></a>

## 🟩 Step 3 · Convert NIfTI to BIDS

Step 3 [pairs scans by filename](../../🔴03-bids/docs/02_00_prepare_bids.md#pair-scans-by-filename), copies NIfTI images independently and preserves the Step 2 originals and original JSON backups. New sidecars include `ADNISubjectID`, `ImageID` and `StudyDate`, with `TaskName: rest` for BOLD only. BOLD and T1w sidecars record their matching Image IDs. Per-participant mappings include `BatchID`, defaulting to the study name or supplied with `--batch-id`.

```text
study/
├── metadata/
│   ├── nifti.json                       # Written after Step 2
│   └── current.json                     # Active dataset, receipt path and hash
├── Step02/                              # Original inputs remain here
└── Step03/
    ├── dataset_description.json
    ├── sourcedata/sub-999S9999.json       # Sessions, paths, hashes and batch ID
    ├── sourcedata/conversion/
    │   ├── conversion.json
    │   ├── conversion-audit.tsv
    │   ├── conversion-hashes.csv
    │   └── original-json/
    │       ├── I901.json
    │       └── I902.json
    └── sub-999S9999/ses-EPII901T1I902/
        ├── func/
        │   ├── sub-999S9999_ses-EPII901T1I902_task-rest_bold.nii.gz
        │   └── sub-999S9999_ses-EPII901T1I902_task-rest_bold.json
        ├── anat/
        │   ├── sub-999S9999_ses-EPII901T1I902_T1w.nii.gz
        │   └── sub-999S9999_ses-EPII901T1I902_T1w.json
        └── sub-999S9999_ses-EPII901T1I902_scans.tsv
```

<a id="stage-04a"></a>

## 🟩 Step 4A · Prepare and verify each pair

Step 4A checks the selected participant and each scan’s date, Image ID and series UID against the BIDS files, conversion hashes and image headers. It uses Step 1 QC to recover missing BOLD phase encoding and Philips slice timing when the evidence is unambiguous. The execution manifest gives the readiness decision and any reason for holding the pair. The example below shows a paired Step 3 conversion. Binding a standalone BIDS import also requires the reviewed selection and independent conversion evidence. [Pair verification guide](../../🔴04-preprocessing-fMRIPrep/a-preparation/docs/02_08_verify_image_pairs.md)

Step 4A updates `metadata/current.json` with the local receipt path and hash. The receipt is in `Step04A/binding/`. Legacy studies may retain `02-bids/binding/`.

```text
$ADNI_WORK_DIR/Step04A/binding/
├── 02.image-validation.csv
├── 03.file-audit.csv
├── 04.epi-execution-manifest.csv
├── 05.execution-plans.json
├── 07.binding-receipt.json              # Input to preprocessing
└── metadata/
    └── preparation.json                 # Evidence for prepared sidecars
```

<a id="stage-04b"></a>

## 🟩 Step 4B · Preprocess each ready pair

The participant report in `Step04B/derivatives/fmriprep/` links to the individual session reports. Step 4B retains the per-pair MRIQC results and validation records under `Step04B/cases/`.

```text
$ADNI_WORK_DIR/
├── work/fmriprep/
└── Step04B/
    ├── preprocessed-pairs.json
    └── derivatives/fmriprep/
        ├── dataset_description.json
        ├── sub-999S9999.html
        └── sub-999S9999/ses-EPII901T1I902/func/
```

<a id="stage-05"></a>

## 🟩 Step 5 · Denoise eligible runs with XCP-D

XCP-D reads `Step04B/derivatives/fmriprep/` and selects the specific BOLD session recorded in the handoff. Successful attempts contribute their validated files to the study dataset. Each attempt's own evidence remains in its case archive.

```text
$ADNI_WORK_DIR/
├── work/xcp_d/
└── Step05/
    ├── processed-pairs.json
    └── derivatives/xcp_d/
        ├── dataset_description.json
        ├── sub-999S9999.html
        └── sub-999S9999/ses-EPII901T1I902/func/
```

<a id="stage-06"></a>

## 🟩 Step 6 · Archive and merge batches

[Pack and verify](../../🔴06-archive-merge/README.md) each completed batch, then merge all complete archive sets into a fresh cohort before pooled review. A single study may skip this step. Each participant ZIP includes its mapping, originals, BIDS files and batch metadata. Keep the ZIPs with the cohort metadata, index and workbook.

For multiple batches, use `adni-work/Batch_001/` in Steps 0–5 for the first batch and `Batch_002/` for the next. In Step 3, set `ADNI_WORK_DIR="/path/to/adni-work/Batch_001"` for the first batch. In Steps 6–9, set `ADNI_WORK_DIR="$BASE_DIR/adni-work"`. Step 7 reads the merged cohort from the recorded Step 6 directory. Keep `review/` and `LONI_download/clindata/` at the parent level for cohort review.

```text
$ADNI_WORK_DIR/
├── Batch_001/
├── Batch_002/
└── Step06/
    ├── archives/
    │   ├── Batch_001/
    │   └── Batch_002/
    └── cohort/
        ├── bids/sourcedata/
        ├── metadata/archive-merge.json
        └── 03-imaging/merged-review.json
```

<a id="stage-07"></a>

## 🟩 Step 7 · Review cohort quality and clinical eligibility

Run [Step 7](../../🔴07-quality-control/README.md) in order. Check the cohort flags, run `preview`, edit `visual_review.tsv` and repeat the preview until review is complete. Finalize imaging decisions once, then check clinical eligibility. The retained table includes pending records. Use the audit to distinguish eligible, pending, held and excluded scans.

```text
$ADNI_WORK_DIR/Step07/
├── cohort-iqms/all_IQMs_with_QC_flags_clean.tsv
├── postprocessing/<config-id>/
│   ├── visual_review.tsv                # Enter visual decisions here
│   ├── review-preview.tsv               # Read provisional decisions and reasons
│   └── finalizations/<id>/final_qc_master.tsv
├── finalization.json                    # Points to the finalized imaging QC table
├── clinical/
└── inclusion/inclusion_audit.tsv
```

<a id="stage-08"></a>

## 🟩 Step 8 · Export eligible scans and analysis results

[Step 8](../../🔴08-export/README.md) exports only runs with `final_qc_status=include` and `INCLUSION_STATUS=eligible`. By default, follow the scan index to the labelled Pearson connectivity matrix for each atlas. [`--format bids`](../../🔴08-export/docs/05_01_load_analysis_outputs.md#eligible-bids-images) copies only eligible Step 3 image pairs to `Step08/analysis/<config-id>/bids/`.

```text
$ADNI_WORK_DIR/Step08/analysis/<config-id>/tsv/999_S_9999/EPII901T1I902/
├── scans.tsv
└── <run_dir>/atlas-<atlas>/
    ├── roi_timeseries.tsv
    └── fc.tsv
```

<a id="stage-09"></a>

## 🟩 Step 9 · Harmonize connectivity across scanner groups

The audit uses the reviewed cohort and scanner labels. After the scanner groups pass review, the ComBat fit writes the original and adjusted connectivity values for the cohort.

```text
$ADNI_WORK_DIR/
├── review/scanners.tsv                  # Reviewed scanner labels
└── Step09/
    ├── audit/
    │   ├── decisions.tsv
    │   └── batch_design.tsv
    └── fit/fc.npz
```

## Error workbook

The pipeline commands append errors to `$ADNI_WORK_DIR/metadata/pipeline_errors.xlsx` after resolving the study folder. The first error, hold or skip creates the file. The **Errors** sheet records the UTC time, stage, command, participant and Image IDs when available, reason, evidence path and run ID. Filter by run ID to review one invocation. A retry can add a new record for the same scan.

For a missing or invalid BOLD `PhaseEncodingDirection`, filter by the EPI Image ID and review the recorded reason. Step 7 records JSON–Mayo mismatches as `Held` or `Reviewed` during `preview` and `finalize`. Use `review-preview.tsv` for the current comparison and inclusion status of each run.

The workbook includes selection holds, DICOM or BIDS conversion and Step 4A holds, and MRIQC, fMRIPrep and XCP-D execution failures or skips reported by the imaging commands. Detailed audits and container logs stay in their stage folders. Earlier audit files remain available at their original paths. Keep the workbook in the private study folder.
