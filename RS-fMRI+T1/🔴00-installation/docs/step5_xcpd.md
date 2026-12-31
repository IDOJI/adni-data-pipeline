# 🟥 Step 5 · XCP-D

## 🟩 Check the shared environment

The [Step 0 setup](00_01_environment.md#run) supplies the Python environment for [Step 5](../../🔴05-postprocessing-XCP-D/README.md). Step 5 uses XCP-D to denoise preprocessed BOLD runs and compute functional connectivity.

From `RS-fMRI+T1/`, check that the command prints its options, including `--preprocessing-dir` and `--step-dir`.

```sh
.venv/bin/python 🔴05-postprocessing-XCP-D/code/04_00_postprocess.py --help
```

## 🟩 Load and verify the XCP-D image

Start [Docker](step4b_docker.md) and keep the [FreeSurfer license](step4b_freesurfer.md) used in Step 4B. From the same folder, check the Docker connection and download the image.

```sh
docker info &&
.venv/bin/python 🔴00-installation/code/00_01_load_images.py --stage step5
```

Look for one `Verified` line ending in `(linux/amd64)`. The loader checks the image digest against the [XCP-D profile](../../🔴05-postprocessing-XCP-D/code/config/xcpd_linc.seeded.example.json), which specifies XCP-D 26.2.0.

## 🟩 Prepare for the first run

Step 5 reuses the license path recorded in Step 4B and creates `$ADNI_WORK_DIR/templateflow/` as needed. To use another writable cache, set `--templateflow` before the first run. See [runtime paths](../../🔴05-postprocessing-XCP-D/docs/04_00_postprocess.md#resources) for details.

After Step 4B finishes, use the [Step 5 command](../../🔴05-postprocessing-XCP-D/README.md#run) with `--dry-run` to check the inputs and preview resource use.
