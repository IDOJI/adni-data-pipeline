# 🟥 Install the full pipeline

## 🟩 Prepare the host

Start with [Step 0 · Run](../README.md#run). Keep the same terminal in `RS-fMRI+T1/` so that `ADNI_WORK_DIR` points to your private study folder. The shared environment already includes [neuroCombat](step9_neurocombat.md).

1. Install [dcm2niix](step2_dcm2niix.md) and check its version.
2. Install and start [Docker](step4b_docker.md). Save your [FreeSurfer license](step4b_freesurfer.md) in the study folder.
3. Install [R](step7_r.md) and run the [cohort QC package installation](step7_r_packages.md).

## 🟩 Load all three images

Run this once for both [Step 4B](step4b_mriqc_fmriprep.md) and [Step 5](step5_xcpd.md). The loader checks each image against its pinned digest and platform.

```sh
command -v dcm2niix &&
command -v Rscript &&
test -s "$ADNI_WORK_DIR/license.txt" &&
docker info &&
.venv/bin/python 🔴00-installation/code/00_01_load_images.py --stage all
```

Look for three `Verified` lines for MRIQC, fMRIPrep and XCP-D. For multiple batches, put a license file in each batch study folder or use the [explicit license path](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_00_preprocess.md#input-paths).

## 🟩 Choose optional tools

- [Rich](step3_python.md#rich) adds a progress display to Step 3.
- [PyArrow](step8_pyarrow.md) enables Parquet. [Rscript](step8_rds.md) from Step 7 also handles RDS.
- For custom atlas extraction, see [atlas sources](../../🔴05-postprocessing-XCP-D/docs/04_03_choose_atlas.md) and [TemplateFlow labels](../../🔴05-postprocessing-XCP-D/docs/04_04_cache_public_atlases.md).

Continue to [Step 1](../../🔴01-selection/README.md).
