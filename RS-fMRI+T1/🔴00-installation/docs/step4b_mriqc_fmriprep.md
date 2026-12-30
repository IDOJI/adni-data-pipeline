# 🟥 Step 4B · MRIQC and fMRIPrep

## 🟩 Load the preprocessing images

Start [Docker](step4b_docker.md) and prepare the [FreeSurfer license](step4b_freesurfer.md). From `RS-fMRI+T1/`, run the loader with the [Step 0 environment](../README.md#run).

```sh
docker info &&
.venv/bin/python 🔴00-installation/code/00_01_load_images.py --stage step4
```

Check for two `Verified` lines. The loader checks the `linux/amd64` images against the [pinned preprocessing configuration](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/local_batch.seeded.example.json). To include XCP-D, use [the full installation](00_01_software.md#load-all-three-images) instead.

## 🟩 Prepare for the first run

MRIQC measures image quality and fMRIPrep produces preprocessed images and confounds. Both use TemplateFlow inside their images and may need network access to fetch templates at runtime. See [Step 4B](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/README.md).
