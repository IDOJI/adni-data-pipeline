# 🟥 Step 4A · NiBabel and NumPy

## 🟩 Check the image libraries

The [shared setup](../README.md#run) installs NiBabel and NumPy. [Step 4A](../../🔴04-preprocessing-fMRIPrep/a-preparation/README.md) uses them to inspect image headers and verify acquisition metadata. Check the installed versions from `RS-fMRI+T1/`.

```sh
.venv/bin/python -c 'import nibabel, numpy; print(nibabel.__version__, numpy.__version__)'
```

For preprocessing after the pair checks, prepare [Docker](step4b_docker.md), the [FreeSurfer license](step4b_freesurfer.md) and the [Step 4B images](step4b_mriqc_fmriprep.md).
