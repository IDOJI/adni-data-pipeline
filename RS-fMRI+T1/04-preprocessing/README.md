# 🟥 Step 4 · Preprocess fMRI with fMRIPrep

## 🟩 Purpose

Run MRIQC and fMRIPrep for each verified BOLD–T1w pair. Stop here if you only need preprocessed images and confounds.

<a id="input"></a>

## 🟩 Required inputs

Keep the [Step 3 binding receipt](../03-bids/README.md#run), your FreeSurfer license and a populated TemplateFlow cache. [Load the MRIQC and fMRIPrep images](../00-installation/README.md#load-the-stage-04-preprocessing-images) before starting.

<a id="paired-session-at-data"></a><a id="input-paths"></a>

The runner finds the verified paths from the study folder. [Inspect the input layout or resume a study](docs/03_00_preprocess.md#input-paths)

<a id="run"></a><a id="run-preprocessing"></a>

## 🟩 Run

```sh
REPO="${REPO:-$HOME/adni-data-pipeline}"
ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"
"$REPO/RS-fMRI+T1/.venv/bin/python" \
  "$REPO/RS-fMRI+T1/04-preprocessing/code/03_00_preprocess.py" "$ADNI_WORK_DIR"
```

Append `--dry-run` to preview the allocation and verify inputs before processing. Use `--max-jobs 2` to cap automatic scheduling at two pairs.

<a id="cleanup-work"></a>

By default, intermediate files are kept. [`--cleanup-work`](docs/03_00_preprocess.md#cleanup-work) permanently deletes a session’s MRIQC and fMRIPrep work directories after its published outputs pass verification. Repeat the option when resuming.

<a id="results"></a>

## 🟩 Expected outputs

Find the preprocessed images, confounds and participant reports in `derivatives/fmriprep/`. Each functional output keeps the verified Image ID session label. The case archive under `03-imaging/results/<PTID>/<pair>/` retains the MRIQC measures and the preprocessing evidence. Completed pairs are listed in `03-imaging/preprocessed-pairs.json`.

## 🟩 Verify

A dry run only previews resource allocation. After processing, match the completed session labels to the Step 3 manifest. Open each participant report and inspect the BOLD-to-T1w alignment and masks.

## 🟩 Next step

[Step 5](../05-postprocessing/README.md)

<a id="code-and-guides"></a>

# 🟥 References

[Code](code/) · [Stage guide](docs/03_00_preprocess.md) · [All guides](docs/) · <a id="processing-order"></a>[Processing diagram](docs/03_00_preprocess.md#processing-order)

<a id="scripts-and-source"></a>[Scheduling and code relationships](docs/03_12_script_reference.md)

Scripts 03.07–03.15 include work from the [statMIND ADNI fMRI protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).
