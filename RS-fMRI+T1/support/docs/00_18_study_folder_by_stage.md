# 🟥 Study folder by stage

[Set up your study](../../🔴00-installation/docs/00_01_environment.md#run) · [Stage commands](../../README.md#steps-and-commands)

Each **Run** block sets `ADNI_WORK_DIR` to the private study and `STEP_NAME` to a folder directly inside it. Set `REPO` and `ADNI_WORK_DIR` to their full paths. Choose a name before the first run. Keep it when resuming and leave the saved folders in place.

The CLI uses the Run examples’ folder names for a new study. Keep the original names when setting `STEP_NAME` explicitly. [Compare new and earlier study paths](../../🔴00-installation/docs/00_01_environment.md#existing-study).

Pass the [Step 2](../../🔴02-dicom-to-nifti/README.md#run) output folder to [Step 3](../../🔴03-bids/README.md#run) using `PREVIOUS_STEP`. The CLI and [Step 3 interface](../gui/README.md) also recognize earlier `Step02` and `Step03` folders. If more than one input exists, specify the exact folder. Each Step 3 participant folder contains its own mapping.

[Step 0](../../🔴00-installation/README.md) keeps the Python environment in the checkout and saves a report for each checked revision under `Step00_installation/`. The examples below use the default folder names.

Each stage owns its execution records. A local `.stage.json` identifies a named output directory. Steps 4B and 5 identify their output inside each participant’s hidden `.execution/` directory. Copy hidden files when backing up a working folder. To restart a stage, first back up its output, remove it, then rerun with the previous inputs. Removing one PTID folder in Step 4B or 5 resets just that participant. Failure reports are historical and never select a run.

Keep raw inputs and downloaded scans in Step 1. To repeat selection, remove only `2.selected-data/`. Keep source ZIPs outside any Step 6 folder you intend to reset. Cohort stages also require their analysis settings and any external review or clinical inputs. Regenerate dependent results if their inputs change.

The trees follow the synthetic participant `999_S_9999`. EPI I901234 was acquired on 2020-01-01 and T1 I902345 on 2020-01-04. Their mapping row has `interval_days=3`.

For new outputs, each participant record uses the PTID and the task name. When resuming an older run, keep its existing `subject.json`. Step 3 stores its record in `sub-<id>_mapping.json`. Keep both files together for earlier two-file Step 3 outputs.

<a id="stage-01"></a>

## 🟩 Step 1 · Select the Image IDs to download

Step 1 matches the EPI and T1 collection entries to ADNI acquisition and quality records. It writes one approved row per EPI with a unique, QC-qualified anatomical reference. Unresolved candidates stay in the review table. The IDA download list contains each approved Image ID once.

```text
$ADNI_WORK_DIR/Step01_selection/
├── 1.clinical-data/
│   ├── EPI.csv
│   ├── T1.csv
│   ├── MRIQC.csv
│   └── NFQ.csv
├── 2.selected-data/
│   ├── 07.run-manifest.json
│   ├── bids_session_mapping.tsv
│   ├── source-qc/
│   └── 999_S_9999/999_S_9999_selection.json
└── 3.downloaded-dcm/
```

<a id="stage-02"></a>

## 🟩 Step 2 · Convert DICOM scans to NIfTI

### 🟨 Download and extract DICOM series

Use `09.download-candidates.txt` in ADNI IDA to download the selected images. Extract the downloads under `Step01_selection/3.downloaded-dcm/`. You can keep each batch in its own folder. The Step 2 command searches recursively for each selected Image ID and checks its participant and acquisition date against Step 1.

```text
$ADNI_WORK_DIR/Step01_selection/3.downloaded-dcm/
├── batch-a/ADNI/999_S_9999/Resting_State/2020-01-01/I901234/
│   ├── <instance-1>.dcm
│   └── …
└── batch-b/999_S_9999/T1/2020-01-04/I902345/
    ├── <instance-1>.dcm
    └── …
```

Pass a common download folder or a single participant folder with `--dicom /path/to/download`. Keep the participant ID, scan date and Image ID directory names intact. [DICOM input layouts](../../🔴01-selection/README.md#output)

### 🟨 Convert DICOM to participant folders

Steps 2, 3 and 4B create `<STEP_NAME>_❌fail/failed_scans.xlsx` beside their output only when there are failures to report. [Step 2](../../🔴02-dicom-to-nifti/docs/02_04_convert_dicom.md#review-failed-pairs-in-excel) lists conversion failures. [Step 3](../../🔴03-bids/docs/02_00_prepare_bids.md#review-unmatched-epis-in-excel) lists EPIs without a unique T1w match.

`dcm2niix` converts each verified series into one compressed NIfTI image and a JSON sidecar. Both filenames retain the participant ID, modality, acquisition date and ADNI Image ID. The audit lists which series converted and which need review.

```text
$ADNI_WORK_DIR/Step02_dicom-to-nifti/
├── 999_S_9999/
│   ├── 999_S_9999_conversion.json
│   ├── EPI/
│   │   ├── 999_S_9999_EPI_2020-01-01_I901234.nii.gz
│   │   └── 999_S_9999_EPI_2020-01-01_I901234.json
│   └── T1/
│       ├── 999_S_9999_T1_2020-01-04_I902345.nii.gz
│       └── 999_S_9999_T1_2020-01-04_I902345.json
└── conversion-audit.tsv
```

<a id="stage-03"></a>

## 🟩 Step 3 · Convert NIfTI to BIDS

Step 3 [keeps the verified Step 1 pairs](../../🔴03-bids/docs/02_00_prepare_bids.md#use-the-recorded-pairs) when available. Otherwise it pairs each EPI with the closest T1w from the same participant within 28 days in either direction and skips ties. It copies NIfTI images independently and reads the original JSON files directly from Step 2. New sidecars include `ADNISubjectID`, `ImageID` and `StudyDate`, with `TaskName: rest` for BOLD only. BOLD and T1w sidecars record their matching Image IDs. Per-participant mappings include `BatchID`, set to the study folder name, and retain the Step 1 receipt path and hash when available.

```text
$ADNI_WORK_DIR/
├── Step02_dicom-to-nifti/                              # Original inputs remain here
└── Step03_BIDS/
    ├── .bidsignore
    ├── sub-999S9999/sub-999S9999_mapping.json  # Includes dataset_description and selection
    └── sub-999S9999/ses-EPII901234T1I902345/
        ├── func/
        │   ├── sub-999S9999_ses-EPII901234T1I902345_task-rest_bold.nii.gz
        │   └── sub-999S9999_ses-EPII901234T1I902345_task-rest_bold.json
        ├── anat/
        │   ├── sub-999S9999_ses-EPII901234T1I902345_T1w.nii.gz
        │   └── sub-999S9999_ses-EPII901234T1I902345_T1w.json
```

<a id="stage-04a"></a>

## 🟩 Step 4A · Prepare and verify each pair

Step 4A checks the selected participant and each scan’s date, Image ID and series UID against the BIDS files, conversion hashes and image headers. It reads QC evidence from the Step 1 selection receipt to recover missing BOLD phase encoding and Philips slice timing when the evidence is unambiguous, saving repaired JSON copies under the binding folder with their original BIDS paths. The execution manifest gives the readiness decision and any reason for holding the pair. The example below shows a paired Step 3 conversion. Binding a standalone BIDS import also requires the reviewed selection and independent conversion evidence. [Pair verification guide](../../🔴04-preprocessing-fMRIPrep/a-preparation/docs/02_08_verify_image_pairs.md)

Step 4A saves the participant’s plans, decisions and repair hashes in `Step04A_preparation/<PTID>/<PTID>_preparation.json`. It writes its receipt to `Step04A_preparation/binding/07.binding-receipt.json`. Legacy studies may retain `02-bids/binding/`.

```text
$ADNI_WORK_DIR/Step04A_preparation/binding/
├── 02.image-validation.csv
├── 03.file-audit.csv
├── 04.epi-execution-manifest.csv
├── 05.execution-plans.json
├── 07.binding-receipt.json              # Step 4B selects the matching receipt
└── metadata/
    ├── preparation.json                 # Original and repaired JSON hashes
    └── sub-999S9999/ses-EPII901234T1I902345/func/
        └── sub-999S9999_ses-EPII901234T1I902345_task-rest_bold.json
```

<a id="stage-04b"></a>

## 🟩 Step 4B · Preprocess Step 3 pairs

Step 4B uses matching Step 4A plans when available. Each plan points to the Step 3 images and the appropriate JSON files. Without Step 4A, Step 4B reads the Step 3 participant mappings and sidecars directly. The [preprocessing guide](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_00_preprocess.md#epi-correction) explains both correction settings. [`Step04B_preprocessing-fMRIPrep_❌fail/failed_scans.xlsx`](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_00_preprocess.md#missing-metadata-report) separates pairs skipped for missing slice timing from sessions that continue without EPI correction. Only enabled corrections can produce entries.

New runs publish only PTID folders in each output directory. Step 4B records direct Step 3 decisions in each participant’s `images/` folder. Completed visits include the native MRIQC and fMRIPrep files. Each participant folder keeps its own execution records, logs and derivatives. Preserve it until the ZIP has been verified. Earlier studies resume in their existing layout.

```text
$ADNI_WORK_DIR/
└── Step04B_preprocessing-fMRIPrep/
    └── 999_S_9999/
        ├── 999_S_9999_preprocessing.json
        ├── .execution/Step04B/           # Verified inputs, logs, work and derivatives
        ├── images/I901234.json          # Direct Step 3 input
        └── sessions/EPII901234T1I902345/
            ├── pair_metadata.json
            ├── mriqc/
            └── fmriprep/
```

<a id="stage-05"></a>

## 🟩 Step 5 · Denoise eligible runs with XCP-D

Step 5 verifies the Step 4B publication and selects the BOLD sessions in the handoff. Check each run’s status in `<PTID>_postprocessing.json`. Only successful runs publish XCP-D derivatives.

```text
$ADNI_WORK_DIR/
└── Step05_postprocessing-XCP-D/
    └── 999_S_9999/
        ├── 999_S_9999_postprocessing.json
        ├── .execution/Step05/            # XCP-D attempts, work and QC evidence
        └── sessions/EPII901234T1I902345/
            ├── archive_ready.json
            ├── pre_qc.json
            └── runs/<run-key>/xcp_d/
```

<a id="stage-06"></a>

## 🟩 Step 6 · Pack and merge participant ZIPs

[Pack and verify](../../🔴06-archive-merge/README.md) each completed study. Each ZIP can travel on its own. In a separate analysis workspace, merge the selected files before pooled review. If the same participant has additional visits, keep their ZIPs in separate folders and pass both paths. A single study can go directly to Step 7.

For a registered merge, use the analysis workspace as `ADNI_WORK_DIR` for Steps 6–9. Step 7 reads `cohort/` from the recorded Step 6 folder. Supply clinical and review records in the analysis workspace when they are not included in every ZIP. [Clinical records in the ZIPs](../../🔴06-archive-merge/docs/06_00_archive.md#clinical-records) are optional.

```text
$ADNI_WORK_DIR/
└── Step06_archive-merge/
    ├── archives/
    │   ├── 999_S_9998.zip
    │   └── 999_S_9999.zip
    └── cohort/
        ├── bids/sub-<id>/sub-<id>_mapping.json
        ├── processing_master.xlsx
        ├── archive-merge.json
        ├── archive-records/999_S_9999/999_S_9999_merge.json
        ├── archive-records/999_S_9999/source-0001/
        ├── archived-clinical/            # When provided by every ZIP
        ├── 03-imaging/images/I901234.json
        └── 03-imaging/merged-review.json
```

<a id="stage-07"></a>

## 🟩 Step 7 · Review cohort quality and clinical eligibility

Run [Step 7](../../🔴07-quality-control/README.md) in order. Check the cohort flags, run `preview`, edit `visual_review.tsv` and repeat the preview until review is complete. Finalize imaging decisions once, then check clinical eligibility. The retained table includes pending records. Use the audit to distinguish eligible, pending, held and excluded scans.

```text
$ADNI_WORK_DIR/Step07_quality-control/
├── 999_S_9999/999_S_9999_quality_control.json
├── cross-date-pairs.tsv                 # Only if EPI and T1w dates differ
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

[Step 8](../../🔴08-export/README.md) exports only runs with `final_qc_status=include` and `INCLUSION_STATUS=eligible`. Each participant’s export record is in `Step08_export/<PTID>/<PTID>_export.json`. By default, follow the scan index to the labelled Pearson connectivity matrix for each atlas. [`--format bids`](../../🔴08-export/docs/05_01_load_analysis_outputs.md#eligible-bids-images) copies only eligible Step 3 image pairs to `Step08_export/analysis/<config-id>/bids/`.

```text
$ADNI_WORK_DIR/Step08_export/analysis/<config-id>/tsv/999_S_9999/EPII901234T1I902345/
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
├── Step01_selection/1.clinical-data/scanners.tsv  # Reviewed scanner labels
└── Step09_harmonization/
    ├── audit/
    │   ├── 999_S_9999/999_S_9999_harmonization_audit.json
    │   ├── decisions.tsv
    │   └── batch_design.tsv
    └── fit/
        ├── 999_S_9999/999_S_9999_harmonization_fit.json
        └── fc.npz
```

## Error workbook

The pipeline commands append errors to `$ADNI_WORK_DIR/<STEP_NAME>_❌fail/pipeline_errors.xlsx` after resolving the study folder. The first error, hold or skip creates the file. The **Errors** sheet records the UTC time, stage, command, participant and Image IDs when available, reason, evidence path and run ID. Participant-specific errors are also saved in `<PTID>/<run-id>.json` inside the failure folder. Filter by run ID to review one invocation. A retry can add a new record for the same scan.

For a missing or invalid BOLD `PhaseEncodingDirection`, filter by the EPI Image ID and review the recorded reason. Step 7 records JSON–Mayo mismatches as `Held` or `Reviewed` during `preview` and `finalize`. Use `review-preview.tsv` for the current comparison and inclusion status of each run.

The workbook includes selection holds, DICOM or BIDS conversion and Step 4A holds, and MRIQC, fMRIPrep and XCP-D execution failures or skips reported by the imaging commands. Detailed audits and container logs stay in their stage folders. Earlier audit files remain available at their original paths. Keep the workbook in the private study folder.
