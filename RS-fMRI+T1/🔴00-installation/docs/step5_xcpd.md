# 🟥 Step 5 · XCP-D

## 🟩 Load the postprocessing image

XCP-D denoises the BOLD runs and computes connectivity. Start [Docker](step4b_docker.md) and reuse the [FreeSurfer license](step4b_freesurfer.md) from Step 4B. If you used [the full installation](00_01_software.md#load-all-three-images), the image is already available.

To load only XCP-D, run this from `RS-fMRI+T1/`.

```sh
docker info &&
.venv/bin/python 🔴00-installation/code/00_01_load_images.py --stage step5
```

Check for one `Verified` line matching the `linux/amd64` image in the [XCP-D profile](../../🔴05-postprocessing-XCP-D/code/xcpd_linc.seeded.example.json).

## 🟩 Plan the template cache

[Step 5](../../🔴05-postprocessing-XCP-D/README.md) creates a writable cache at `$ADNI_WORK_DIR/templateflow/` as needed. See [runtime paths](../../🔴05-postprocessing-XCP-D/docs/04_00_postprocess.md#resources) to choose a different location.
