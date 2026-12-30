# 🟥 Steps 4B and 5 · FreeSurfer license

## 🟩 Place the license file

If you need a license, request one using the [FreeSurfer registration form](https://surfer.nmr.mgh.harvard.edu/registration.html). Save the issued file as `license.txt` directly under the private `ADNI_WORK_DIR` from [Step 0](00_01_environment.md#run). Keep it outside the repository.

```sh
test -s "$ADNI_WORK_DIR/license.txt" && test -r "$ADNI_WORK_DIR/license.txt"
```

A successful check confirms that the file is readable and nonempty. [Step 4B](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_00_preprocess.md#input-paths) accepts `--license "/absolute/path/to/license.txt"` for a shared license outside the study folder. [Step 5](../../🔴05-postprocessing-XCP-D/docs/04_00_postprocess.md#resources) reuses the preprocessing setting.
