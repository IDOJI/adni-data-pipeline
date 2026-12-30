# 🟥 Step 4B · Run options

## 🟩 Set the study paths

In the [Run block](../README.md#run), set `REPO` to the absolute path of the repository and `ADNI_WORK_DIR` to the absolute path of the study folder. For example, if the dataset is `/path/to/adni-work/Step03_BIDS/`, use `/path/to/adni-work` as the study folder.

Set `PREVIOUS_STEP` to the folder name you used for `STEP_NAME` in Step 3. The command passes `$ADNI_WORK_DIR/$PREVIOUS_STEP` to `--bids`. For a dataset at `/path/to/adni-work/Step03_BIDS/`, use `PREVIOUS_STEP="Step03_BIDS"`.

New runs use `Step04B_preprocessing-fMRIPrep` by default. To choose another folder directly inside the study, edit `STEP_NAME`. The command passes `$ADNI_WORK_DIR/$STEP_NAME` to `--step-dir`. Use the same name for retries.

Remove the leading `#` from each option you need and edit its value. Each `set -- "$@"` line adds an option to the command. The final `"$@"` passes the options to Python and preserves spaces in paths.

## 🟩 Choose the inputs

Step 4B uses the selected Step 3 dataset and its matching Step 4A receipt when available. See [dataset selection and verification](03_00_preprocess.md#input-paths) for ambiguous inputs and incomplete preparation.

- If the study contains several datasets, set `PREVIOUS_STEP` to the folder you want to process. If you omit `--bids`, automatic discovery requires a single dataset.
- Use `--binding` to select a specific `07.binding-receipt.json`. When you also supply `--bids`, the receipt must refer to that dataset.
- Use `--pairs` on the first run to select a subset. Put one EPI key per line in `keys.txt`, using the participant ID, BOLD acquisition date and BOLD Image ID. A synthetic example is `999_S_9999:2020-01-01:I901234`.
- Use `--license` if the FreeSurfer license is stored outside the default `$ADNI_WORK_DIR/license.txt` path.

## 🟩 Choose the corrections

Both corrections default to `on`. Uncomment `--slice-timing-correction on` or `--epi-correction on` and change the value to `off` to disable that correction. See the [decision table](03_00_preprocess.md#correction-table) for missing metadata and Excel entries.

## 🟩 Preview the run and set resource limits

Start Docker and uncomment `--dry-run` to check the selection and preview the allocation without launching imaging jobs. Review the pending pairs, concurrent jobs and memory per job. Comment out `--dry-run` to start processing. Use `--help` to print the command syntax and exit.

The CPU and memory values in the example are total ceilings across workers. Set `--max-cpus` and `--max-memory-gib` independently to fit the host and Docker limits.

Leave both job options commented for automatic scheduling. To control concurrency, choose one.

- `--max-jobs 2` lets the scheduler choose up to two concurrent pairs.
- `--jobs 2` requests two concurrent pairs from the first batch. Each worker needs at least one CPU and 8 GiB of available memory.

See [resource allocation](03_12_script_reference.md#resource-limits) for the preview fields and scheduling limits.

## 🟩 Keep or remove work files

Step 4B keeps temporary work files by default. **Deletion is permanent.** Check which files you need for reuse or archiving before enabling one cleanup option.

- `--cleanup-fmriprep-work` removes only the fMRIPrep work directory.
- `--cleanup-work` removes both the MRIQC and fMRIPrep work directories.

Cleanup applies after verification to sessions published during the current run. Step 4B keeps the published reports and preprocessed images. See [cleanup checks and paths](03_00_preprocess.md#cleanup-work) for details.

## 🟩 Resume a run

Repeat the command with the same study and output folder. Step 4B reuses the recorded inputs and correction settings when you omit those options. Repeat the cleanup option if you want to remove work files for newly published sessions. See [recovery steps](03_00_preprocess.md#resume) for held pairs, failed attempts and interrupted containers.
