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

Use the [Step 3 dataset](../../🔴03-bids/README.md#output) and the Step 1 selection receipt. The default receipt is `Step01_selection/images/07.run-manifest.json`. Step 4A also recognizes the recorded Step 1 folder. For a [BIDS dataset rebuilt from participant ZIPs](../../🔴06-archive-merge/docs/06_00_archive.md#reprocess-from-participant-zips), use the portable verification records in that dataset.

### 🟨 How Step 4A fills missing metadata

Step 4A uses the Step 1 selection receipt to find the records for each scan. It fills a missing field only when the evidence supports a single value.

| Missing JSON field | ADNI CSV source | How Step 4A checks and fills the value |
| --- | --- | --- |
| `SeriesInstanceUID` (BOLD or T1w) | `EPI.csv` for BOLD or `T1.csv` for T1w. Step 1 uses `MRIQC.csv` if the collection lacks the ID. | Match the selected series ID to the Step 2 DICOM conversion record before restoring it. |
| `PhaseEncodingDirection` (BOLD) | `MAYO_GO2.csv` supplies the AP or PA direction. | Use `MRIQC.csv` to confirm the scan, then map AP or PA to the NIfTI voxel axis and direction. |
| `SliceTiming` (Philips BOLD) | `NFQ.csv` supplies the acquisition time of each slice. | Match the scan using `MRIQC.csv` and check the repetition time and slice count. Convert the times to seconds from the first slice and order them by the BIDS slice direction. |

For a Step 3 dataset, Step 4A updates the image JSON and its hash in the participant mapping. For a dataset rebuilt from ZIPs, it prepares a JSON copy in `binding/metadata/`. In both cases, `binding/metadata/preparation.json` records the changes.

<a id="run"></a>

## 🟩 Run

- `REPO` — The full path to the `adni-data-pipeline/` repository from Step 0.
- `ADNI_WORK_DIR` — The full path to the private study folder from Step 0. After a ZIP merge, use the Step 6 output path, such as `/path/to/adni-work/Reprocess`.
- `STEP_NAME` — The folder name for the readiness checks and records used by Step 4B. Use `Step04A_preparation` by default and keep the same name for retries.

Step 4A finds `bids/` in a merged study and checks each session against its batch records. If the study has several BIDS folders, append `--bids "$ADNI_WORK_DIR/Step03_BIDS"` with the folder you want to use. To select another Step 1 receipt, append `--selection "/path/to/07.run-manifest.json"`.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step04A_preparation"

"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py" \
  "$ADNI_WORK_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"
```

<a id="output"></a>

## 🟩 Output

Keep the BIDS dataset and the entire binding folder (`Step04A_preparation/binding/` by default) in place. Step 4B reads `07.binding-receipt.json` and rechecks the files it lists.

### 🟨 Check pair readiness

In `04.epi-execution-manifest.csv`, look for `PREPROCESSING_READY=True` and [review any holds](docs/02_08_verify_image_pairs.md#read-the-decision).

## 🟩 Next

[Step 4B](../b-preprocessing/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
