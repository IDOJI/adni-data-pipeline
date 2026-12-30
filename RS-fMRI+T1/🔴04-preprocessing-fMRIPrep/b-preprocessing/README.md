# 🟥 Step 4B · Preprocess fMRI

## 🟩 Purpose

Run MRIQC and fMRIPrep on Step 3 BOLD–T1w pairs with usable slice timing to produce quality measures, preprocessed images and confounds.

## 🟩 Input

Use the [Step 3 BIDS dataset](../../🔴03-bids/README.md#output) with its participant mappings, NIfTI images and JSON sidecars. Step 4B automatically uses the matching Step 4A receipt when available. It processes only approved pairs, reading repaired JSON copies from Step 4A and all other inputs from Step 3.

If several receipts match, use `--binding "/path/to/07.binding-receipt.json"` to select one. If preparation records exist but none matches the dataset, or a verified file has changed, Step 4B stops. [Input selection and retries](docs/03_00_preprocess.md#input-paths)

Keep the [FreeSurfer license](../../🔴00-installation/docs/step4b_freesurfer.md) at `$ADNI_WORK_DIR/license.txt` and install the [MRIQC and fMRIPrep images](../../🔴00-installation/docs/step4b_mriqc_fmriprep.md).

### 🟨 Missing metadata when running directly from Step 3

When you skip Step 4A, Step 4B uses the Step 3 JSON files as they are. The table assumes the pair passes the other input checks.

| Missing JSON field | What Step 4B does |
| --- | --- |
| `SeriesInstanceUID` (BOLD or T1w) | Continue with the pair. Step 4B checks the Image IDs, pairing and file hashes against the participant mapping. |
| `PhaseEncodingDirection` (BOLD) | Continue preprocessing without SyN distortion correction. An invalid direction or a conflict with the NIfTI axis skips the entire pair. |
| `SliceTiming` (BOLD) | Skip the entire BOLD–T1w pair before MRIQC. Empty or invalid timing values also skip the pair. |

Check `decision` and `reason` in the [BOLD image record](docs/03_00_preprocess.md#epi-correction) to see why Step 4B skipped a pair or omitted correction.

<a id="run"></a>

## 🟩 Run 💝

- `REPO` — The full path to the `adni-data-pipeline/` repository from Step 0.
- `ADNI_WORK_DIR` — The study folder containing `Step03_BIDS/`. For multiple datasets, append `--bids "$ADNI_WORK_DIR/Step03_BIDS"` with the folder you want to use.
- `STEP_NAME` — The folder name for MRIQC and fMRIPrep results. Use `Step04B_preprocessing-fMRIPrep` by default and keep the same name for retries.

### 🟨 Choose EPI distortion correction

Step 4B skips the entire pair before MRIQC if BOLD `SliceTiming` is missing, empty or invalid. For the remaining pairs, choose the [SyN correction setting](docs/03_00_preprocess.md#epi-correction).

| Option | With valid `PhaseEncodingDirection` | Without `PhaseEncodingDirection` |
|---|---|---|
| `--epi-correction on` (default) | Request SyN correction | Skip correction and continue preprocessing |
| `--epi-correction off` | Skip correction | Skip correction |

Append `--dry-run` to preview the counts before starting jobs.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step04B_preprocessing-fMRIPrep"

"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py" \
  "$ADNI_WORK_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"
```

<a id="cleanup-work"></a>

### 🟨 Free disk space after each session

**[`--cleanup-fmriprep-work`](docs/03_00_preprocess.md#cleanup-work) permanently deletes only the session’s temporary fMRIPrep files after its published outputs pass verification.** Step 4B keeps MRIQC work, reports and preprocessed images. Repeat the option when resuming.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step04B_preprocessing-fMRIPrep"

"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py" \
  "$ADNI_WORK_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME" --cleanup-fmriprep-work
```

<a id="output"></a>

## 🟩 Output

For a direct Step 3 run, open `Step04B_preprocessing-fMRIPrep/images/I901234.json` for BOLD image I901234. Each [image record](docs/03_00_preprocess.md#epi-correction) lists its batch, paired T1w, timing, phase-encoding direction and correction decision. Skipped images have their own records even when every session is skipped.

For a run using Step 4A, check `cohort.json` for the selected receipt and `05.execution-plans.json` in its folder for each image and JSON path.

Compare the published `pairs` in [`preprocessed-pairs.json`](docs/03_00_preprocess.md#pair-archives) with the planned sessions. Check the correction method, alignment and masks in the reports under `Step04B_preprocessing-fMRIPrep/derivatives/fmriprep/`.

## 🟩 Next

[Step 5](../../🔴05-postprocessing-XCP-D/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
