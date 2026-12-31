# 🟥 Step 4A · Prepare inputs for preprocessing

## 🟩 Purpose

Recover missing BOLD metadata from verified sources and check each BOLD–T1w pair before preprocessing.

```text
Hold the pair if any of these checks fail
├── Scanner details
│   ├── For each scan, compare the Step 1 record from ADNI CSVs
│   │   with the JSON metadata extracted from DICOM.
│   ├── Compare the BOLD and T1w JSON files with each other.
│   └── Manufacturer and field strength must match.
│       Scanner models must also agree when recorded.
└── BOLD slice timing
    └── The number of SliceTiming values in the BOLD JSON
        must equal the number of slices in the NIfTI image.
```

## 🟩 Input

Use the complete [Step 3 dataset](../../🔴03-bids/README.md#output). Step 4A checks each `sub-*_mapping.json` checksum and verifies the BIDS images and sidecars. The participant records contain the selected scans, QC decisions and metadata needed for repairs. For a [BIDS dataset rebuilt from participant ZIPs](../../🔴06-archive-merge/docs/06_00_archive.md#reprocess-from-participant-zips), use the verification records in that dataset.

To prepare copied participants, place their complete `sub-*` folders directly inside `Step03_BIDS/`. Keep the mapping with its selection evidence and all recorded images and sidecars. For older two-file inputs, include `subject.json` too.

### 🟨 How Step 4A fills missing metadata

Step 4A fills a missing field only when the saved evidence supports a single value.

| Missing JSON field | ADNI CSV source | How Step 4A checks and fills the value |
| --- | --- | --- |
| `SeriesInstanceUID` (BOLD or T1w) | `EPI.csv` for BOLD or `T1.csv` for T1w. Step 1 uses `MRIQC.csv` if the collection lacks the ID. | Check the selected series ID against the DICOM evidence recorded in the participant mapping. |
| `PhaseEncodingDirection` (BOLD) | `MAYO_GO2.csv` supplies the AP or PA direction. | Use `MRIQC.csv` to confirm the scan, then map AP or PA to the NIfTI voxel axis and direction. |
| `SliceTiming` (Philips BOLD) | `NFQ.csv` supplies the acquisition time of each slice. | Match the scan using `MRIQC.csv` and check the repetition time and slice count. Convert the times to seconds from the first slice and order them by the BIDS slice direction. |

Step 4A saves only repaired image JSON files under `binding/metadata/`, using the same relative paths as Step 3. The Step 3 JSON files, NIfTI images and participant mappings stay intact. `binding/metadata/preparation.json` lists the original and repaired hashes.

<a id="run"></a>

## 🟩 Run 💝

- `REPO` — The full path to the `adni-data-pipeline/` repository from Step 0.
- `ADNI_WORK_DIR` — The full path to the private study folder from Step 0. After a ZIP merge, use the Step 6 output path, such as `/path/to/adni-work/Reprocess`.
- `STEP_NAME` — The folder name for the readiness checks and records used by Step 4B. Use `Step04A_preparation` by default and keep the same name for retries.
- `PREVIOUS_STEP` — The folder name you used for `STEP_NAME` in Step 3, usually `Step03_BIDS`. After a Step 6 ZIP merge, use `bids` for the dataset in `Reprocess/bids/`.

For an older dataset without saved selection evidence, append `--selection "/path/to/07.run-manifest.json"` to specify the Step 1 receipt. With complete participant records, this option verifies the supplied receipt’s hash.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step04A_preparation"
PREVIOUS_STEP="Step03_BIDS"

"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py" \
  "$ADNI_WORK_DIR" \
  --bids "$ADNI_WORK_DIR/$PREVIOUS_STEP" \
  --step-dir "$ADNI_WORK_DIR/$STEP_NAME"
```

<a id="output"></a>

## 🟩 Output

Each participant’s `<PTID>_preparation.json` records readiness decisions, file hashes and execution plans. Existing runs keep their `subject.json` on resume. Keep the BIDS dataset and the entire binding folder (`Step04A_preparation/binding/` by default) in place. Step 4B automatically uses the matching `07.binding-receipt.json` to select approved pairs and their JSON files.

### 🟨 Folder Tree

```text
$ADNI_WORK_DIR/
└── Step04A_preparation/
    ├── 999_S_0001/
    │   └── 999_S_0001_preparation.json
    └── binding/
        ├── 02.image-validation.csv
        ├── 03.file-audit.csv
        ├── 04.epi-execution-manifest.csv
        ├── 05.execution-plans.json
        ├── 06.summary.json
        ├── 07.binding-receipt.json
        ├── records/
        │   ├── pairs.json
        │   ├── adni_verification.json
        │   └── ...                        # Selected scans, ages and QC evidence
        └── metadata/
            ├── preparation.json
            └── sub-999S0001/ses-EPII801449T1I902451/func/
                └── sub-999S0001_ses-EPII801449T1I902451_task-rest_bold.json
```

In this example, Step 4A repaired only the BOLD JSON. Step 4B uses that copy and reads both NIfTI images and the T1w JSON from Step 3.

### 🟨 Check pair readiness

In `04.epi-execution-manifest.csv`, look for `PREPROCESSING_READY=True` and [review any holds](docs/02_08_verify_image_pairs.md#read-the-decision).

## 🟩 Next

[Step 4B](../b-preprocessing/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
