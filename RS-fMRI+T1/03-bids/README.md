# 🟥 Step 3 · Convert NIfTI to BIDS

## 🟩 Purpose

Organize the Step 2 images into one BIDS session per selected BOLD–T1w pair and verify both images before preprocessing.

<a id="input"></a>

## 🟩 Required inputs

- [Step 1](../01-selection/README.md#results) provides the selection receipt (`01-selection/images/07.run-manifest.json`) and pair mapping (`metadata/bids_session_mapping.tsv`).
- [Step 2](../02-dicom-to-nifti/README.md#results) provides the NIfTI images and JSON files in each participant’s `EPI/` and `T1/` folders.

<a id="run"></a><a id="verify-the-boldt1w-pairs"></a>

## 🟩 Run

`convert` uses the last successful Step 2 output and writes `bids/`. Then `bind` checks both images against the Step 1 selection and the recorded file hashes.

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" convert &&
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/03-bids/code/02_00_prepare_bids.py" "$ADNI_WORK_DIR" bind
```

If `bids/` already exists, [verify it](docs/02_08_verify_image_pairs.md) or [choose a fresh destination](docs/02_00_prepare_bids.md#choose-a-revised-bids-destination).

<a id="results"></a>

## 🟩 Expected outputs

Each BIDS session identifies one pair. In this example, participant `123_S_4567` has EPI Image ID 801 and T1w Image ID 902.

```text
bids/
├── dataset_description.json
├── participants.tsv
└── sub-123S4567/
    └── ses-EPII801T1I902/
        ├── func/
        │   ├── sub-123S4567_ses-EPII801T1I902_task-rest_bold.nii.gz
        │   └── sub-123S4567_ses-EPII801T1I902_task-rest_bold.json
        └── anat/
            ├── sub-123S4567_ses-EPII801T1I902_T1w.nii.gz
            └── sub-123S4567_ses-EPII801T1I902_T1w.json
```

The first `bind` writes the execution manifest and `02-bids/binding/07.binding-receipt.json`. For a new BIDS path, use the folder printed by `bind`.

## 🟩 Verify

In the reported folder, open `04.epi-execution-manifest.csv` and check `PREPROCESSING_READY` for each pair. A missing or invalid BOLD `PhaseEncodingDirection` skips that pair. See `metadata/pipeline_errors.xlsx` and the [recovery instructions](docs/02_00_prepare_bids.md#restore-a-missing-phase-encoding-direction). Binding fails if no pair qualifies.

## 🟩 Next step

[Step 4](../04-preprocessing/README.md)

<a id="code-and-guides"></a>

# 🟥 References

[Code](code/) · [Stage guide](docs/02_00_prepare_bids.md) · [All guides](docs/)

The DICOM inventory, Philips timing and session QC tools use code from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
