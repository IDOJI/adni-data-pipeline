# 🟥 Step 4 · Preprocess fMRI with fMRIPrep

## 🟩 Purpose

Run MRIQC and fMRIPrep for each verified BOLD–T1w pair. Stop here if you only need preprocessed images and confounds.

<a id="input"></a>

## 🟩 Required inputs

Keep the [Step 3 binding receipt](../03-bids/README.md#run), your FreeSurfer license and a populated TemplateFlow cache. [Load the MRIQC and fMRIPrep images](../support/docs/00_03_installation.md#load-the-stage-04-preprocessing-images) before starting.

Step 4 uses the verified BOLD JSON and needs no Mayo path. Step 3 skips pairs with missing or invalid `PhaseEncodingDirection` and logs the reason in `metadata/pipeline_errors.xlsx`. [Optional Mayo recovery](../03-bids/docs/02_00_prepare_bids.md#restore-a-missing-phase-encoding-direction) happens before binding. [Step 7](../07-quality-control/docs/06_00_review_cohort.md#phase-encoding-review) compares directions during final QC.

<a id="paired-session-at-data"></a><a id="input-paths"></a>

The runner mounts only the verified pair in the container at `/data`. [Raw BIDS and paired-session trees](docs/03_00_preprocess.md#input-paths) · [External BIDS](../support/docs/00_04_setup.md#external-bids)

<a id="run"></a>

## 🟩 Run

[Set up Python](../support/docs/00_03_installation.md#install-the-python-environment) once. Use the same [study folder](../support/docs/00_04_setup.md) throughout. These defaults preserve paths already set in this terminal.

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
```

<a id="run-preprocessing"></a>

### 🟨 Default binding

Preview the allocation before starting. Remove `--dry-run` from the same command to process the scans.

```sh
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/04-preprocessing/code/03_00_preprocess.py" "$ADNI_WORK_DIR" --dry-run
```

<a id="revised-binding"></a>

### 🟨 Revised BIDS and binding

For a [revised dataset](../03-bids/docs/02_00_prepare_bids.md#choose-a-revised-bids-destination), point to its BIDS folder and matching receipt. Select a receipt explicitly when a non-default binding exists under `02-bids/` and preprocessing has yet to start.

```sh
BIDS="$ADNI_WORK_DIR/02-bids/revised-rawdata"
BINDING="$ADNI_WORK_DIR/02-bids/revised-binding/07.binding-receipt.json"
"$REPO/RS-fMRI/.venv/bin/python" \
  "$REPO/RS-fMRI/04-preprocessing/code/03_00_preprocess.py" "$ADNI_WORK_DIR" \
  --bids "$BIDS" --binding "$BINDING" --dry-run
```

Keep both flags when you remove `--dry-run`. An existing `03-imaging/cohort.json` fixes the receipt and cohort for a resumed run. Use a fresh study for a different cohort.

### 🟨 Set the number of concurrent pairs

New automatic allocations use the full CPU budget available to the host and Docker, subject to system quotas, active reservations and any explicit `--max-cpus`. One pair can use all available CPUs. Multiple pairs share an equal per-container quota. Fixed-seed workers use one OpenMP thread per process and run independent tasks in parallel. Actual utilization depends on the processing stage, memory and disk. Resuming a study keeps its saved quotas.

Append `--jobs 2` to run two pairs concurrently from the first batch. This uses configured CPU and memory capacity without first-pair calibration or a live idle-resource estimate. Disk and reservation checks still apply. For automatic scheduling with a ceiling, use `--max-jobs 2` instead.

<a id="results"></a>

## 🟩 Expected outputs

Find the preprocessed images, confounds and participant reports in `derivatives/fmriprep/`. Each functional output keeps the verified Image ID session label. The case archive under `03-imaging/results/<PTID>/<pair>/` retains the MRIQC measures and the preprocessing evidence. Completed pairs are listed in `03-imaging/preprocessed-pairs.json`.

## 🟩 Verify

A dry run only previews resource allocation. After processing, match the completed session labels to the Step 3 manifest. Open each participant report and inspect the BOLD-to-T1w alignment and masks.

## 🟩 Next step

Continue to [Step 5 · Denoise and compute connectivity](../05-postprocessing/README.md).

<a id="code-and-guides"></a>

# 🟥 References

[Code](code/) · [Stage guide](docs/03_00_preprocess.md) · [All guides](docs/) · <a id="processing-order"></a>[Processing diagram](docs/03_00_preprocess.md#processing-order)

<a id="scripts-and-source"></a>[Script table and origins](docs/03_12_script_reference.md)

Scripts 03.12 and 03.14–03.15 are unchanged and 03.07–03.11 and 03.13 are adapted from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
