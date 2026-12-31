# 🟥 Set up the environment

First set up the shared Python environment and your study folder. New studies keep Step 1 input tables in `Step01_selection/1.clinical-data/` and downloaded DICOMs in `Step01_selection/3.downloaded-dcm/`. Existing studies keep their original paths.

<a id="run"></a>
<a id="output"></a>

- [🟩 Step 0 · Set up the environment](docs/00_01_environment.md)
  - [Configure paths and inspect Docker commands for manual runs](docs/00_02_manual_setup.md) (optional)

<a id="installation"></a>
<a id="stage-guides"></a>

# 🟥 Installation

Install the tools for the stages you plan to run. Step 2 requires dcm2niix. Step 4B requires Docker, a FreeSurfer license and the MRIQC and fMRIPrep images.

From `RS-fMRI+T1/`, follow the guides below using the paths you set in Step 0. Complete the Python check before starting scan selection.

- [🟩 Step 1 · Selection](../🔴01-selection/README.md)
  - [Check the Python environment](docs/step1_python.md)
- [🟩 Step 2 · DICOM to NIfTI](../🔴02-dicom-to-nifti/README.md)
  - [dcm2niix](docs/step2_dcm2niix.md)
- [🟩 Step 3 · BIDS](../🔴03-bids/README.md)
  - [Python and optional Rich output](docs/step3_python.md)
- [🟩 Step 4 · fMRIPrep preprocessing](../🔴04-preprocessing-fMRIPrep/README.md)
  - [🟨 Step 4A · Preparation](../🔴04-preprocessing-fMRIPrep/a-preparation/README.md)
    - [Check NiBabel and NumPy](docs/step4a_python.md)
  - [🟨 Step 4B · MRIQC and fMRIPrep](../🔴04-preprocessing-fMRIPrep/b-preprocessing/README.md)
    - [Docker](docs/step4b_docker.md)
    - [FreeSurfer license](docs/step4b_freesurfer.md)
    - [MRIQC and fMRIPrep images](docs/step4b_mriqc_fmriprep.md)
- [🟩 Step 5 · XCP-D postprocessing](../🔴05-postprocessing-XCP-D/README.md)
  - [XCP-D](docs/step5_xcpd.md)
- [🟩 Step 6 · Archive and merge](../🔴06-archive-merge/README.md)
  - [Check Python and openpyxl](docs/step6_python.md)
- [🟩 Step 7 · Quality control](../🔴07-quality-control/README.md)
  - [R and Rscript for QC and Step 8 RDS exports](docs/step7_r.md)
  - [R packages](docs/step7_r_packages.md)
- [🟩 Step 8 · Export](../🔴08-export/README.md)
  - [PyArrow for Parquet](docs/step8_pyarrow.md)
- [🟩 Step 9 · Harmonization](../🔴09-harmonization/README.md)
  - [Check the neuroCombat version](docs/step9_neurocombat.md)

## 🟩 Next

[Step 1](../🔴01-selection/README.md)

# 🟥 References

[Guides](#installation) · [Code](code/)
