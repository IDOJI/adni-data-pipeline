# 🟥 Step 3 · Change the BIDS output folder

## Choose a new folder

In the [Step 3 Run block](../README.md#run), keep `REPO`, `ADNI_WORK_DIR` and `PREVIOUS_STEP` from the first run. Set `STEP_NAME` to a new or empty folder directly under `ADNI_WORK_DIR`.

```sh
STEP_NAME="revised-rawdata"
```

Run the block with that change. The `--bids` argument sends the output to `$ADNI_WORK_DIR/revised-rawdata/`.

## Select the dataset for Step 4A

If the study now contains more than one BIDS dataset, add `--bids "$ADNI_WORK_DIR/revised-rawdata"` to the [Step 4A command](../../🔴04-preprocessing-fMRIPrep/a-preparation/README.md#run).
