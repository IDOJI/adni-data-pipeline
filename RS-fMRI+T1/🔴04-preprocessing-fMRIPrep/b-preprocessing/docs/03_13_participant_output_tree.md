# 🟥 Participant output trees

[Step 4B](#step4b-tree) · [FreeSurfer](#freesurfer) · [Step 5](#step5-tree)

<a id="local-tree"></a>

## 🟩 Show every recorded file for one participant

Use the study folder and a PTID from [Step 4B](../README.md#output) or [Step 5](../../../🔴05-postprocessing-XCP-D/README.md#output). Set `STEP_NAME` to the folder you used. The command reads only the participant record (`<PTID>_preprocessing.json` for Step 4B, `<PTID>_postprocessing.json` for Step 5 or `subject.json` for older runs) and prints its own name and each path recorded in `files_sha256`. It includes all visits and runs. The listing describes the published inventory. Use Step 6 to verify the files before archiving or transfer.

```sh
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step04B_preprocessing-fMRIPrep"
# STEP_NAME="Step05_postprocessing-XCP-D"
PTID="999_S_0001"

python3 - "$ADNI_WORK_DIR/$STEP_NAME/$PTID" <<'PYTHON'
import json
import sys
from pathlib import Path

folder = Path(sys.argv[1])
paths = [folder / f"{folder.name}_preprocessing.json",
         folder / f"{folder.name}_postprocessing.json", folder / "subject.json"]
records = [path for path in paths if path.is_file()]
if len(records) != 1 or records[0].is_symlink():
    raise SystemExit("Expected one participant record")
record = json.loads(records[0].read_text(encoding="utf-8"))
tree = {records[0].name: {}}
for filename in record["files_sha256"]:
    branch = tree
    for part in Path(filename).parts:
        branch = branch.setdefault(part, {})

def show(branch, indent=""):
    for index, name in enumerate(sorted(branch), 1):
        last = index == len(branch)
        children = branch[name]
        print(indent + ("└── " if last else "├── ") + name + ("/" if children else ""))
        if children:
            show(children, indent + ("    " if last else "│   "))

print(folder.name + "/")
show(tree)
PYTHON
```

<a id="step4b-tree"></a>

## 🟩 Step 4B · MRIQC and fMRIPrep

This example follows one participant and one successful visit from Step 3. The image decision file appears only with direct Step 3 input. The example uses SyN distortion correction, FreeSurfer surfaces and 91k CIFTI output. Correction settings and software versions can change the files. Each participant’s `<PTID>_preprocessing.json` lists the exact relative paths and SHA-256 hashes in `files_sha256`. In log paths, `<run-id>` identifies the execution. [FreeSurfer files](#freesurfer) follow this tree.

```text
$ADNI_WORK_DIR/
└── Step04B_preprocessing-fMRIPrep/
    └── 999_S_0001/
        ├── .execution/Step04B/
        │   ├── output.json
        │   ├── step3-inputs.json
        │   ├── preprocessed-pairs.json
        │   ├── resources/
        │   ├── results/
        │   ├── derivatives/
        │   └── work/
        ├── 999_S_0001_preprocessing.json
        ├── images/
        │   └── I801449.json
        └── sessions/
            └── EPII801449T1I902451/
                ├── pair_metadata.json
                ├── fmriprep/
                │   ├── .bidsignore
                │   ├── dataset_description.json
                │   ├── desc-aparcaseg_dseg.tsv
                │   ├── desc-aseg_dseg.tsv
                │   ├── sub-999S0001.html
                │   ├── logs/
                │   │   ├── CITATION.bib
                │   │   ├── CITATION.html
                │   │   ├── CITATION.md
                │   │   └── CITATION.tex
                │   ├── sourcedata/
                │   │   └── freesurfer/
                │   │       ├── fsaverage/
                │   │       ├── fsaverage5/
                │   │       └── sub-999S0001_ses-EPII801449T1I902451/
                │   └── sub-999S0001/
                │       ├── figures/
                │       │   ├── sub-999S0001_ses-EPII801449T1I902451_desc-about_T1w.html
                │       │   ├── sub-999S0001_ses-EPII801449T1I902451_desc-conform_T1w.html
                │       │   ├── sub-999S0001_ses-EPII801449T1I902451_desc-reconall_T1w.svg
                │       │   ├── sub-999S0001_ses-EPII801449T1I902451_desc-summary_T1w.html
                │       │   ├── sub-999S0001_ses-EPII801449T1I902451_dseg.svg
                │       │   ├── sub-999S0001_ses-EPII801449T1I902451_fmapid-auto00000_desc-anat_fieldmap.svg
                │       │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin2009cAsym_T1w.svg
                │       │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin6Asym_T1w.svg
                │       │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-carpetplot_bold.svg
                │       │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-compcorvar_bold.svg
                │       │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-confoundcorr_bold.svg
                │       │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-coreg_bold.svg
                │       │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-fmapCoreg_bold.svg
                │       │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-rois_bold.svg
                │       │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-sdc_bold.svg
                │       │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-summary_bold.html
                │       │   └── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-validation_bold.html
                │       └── ses-EPII801449T1I902451/
                │           ├── anat/
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_desc-aparcaseg_dseg.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_desc-aseg_dseg.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_desc-brain_mask.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_desc-brain_mask.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_desc-preproc_T1w.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_desc-preproc_T1w.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_desc-ribbon_mask.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_desc-ribbon_mask.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_dseg.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_from-MNI152NLin2009cAsym_to-T1w_mode-image_xfm.h5
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_from-MNI152NLin6Asym_to-T1w_mode-image_xfm.h5
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_from-T1w_to-MNI152NLin2009cAsym_mode-image_xfm.h5
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_from-T1w_to-MNI152NLin6Asym_mode-image_xfm.h5
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_from-T1w_to-fsnative_mode-image_xfm.txt
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_from-fsnative_to-T1w_mode-image_xfm.txt
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-L_curv.shape.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-L_desc-cortex_mask.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-L_desc-cortex_mask.label.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-L_inflated.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-L_midthickness.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-L_pial.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-L_space-fsLR_den-32k_midthickness.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-L_space-fsLR_den-32k_pial.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-L_space-fsLR_den-32k_white.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-L_space-fsLR_desc-msmsulc_sphere.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-L_space-fsLR_desc-reg_sphere.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-L_space-fsaverage_desc-reg_sphere.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-L_sphere.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-L_sulc.shape.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-L_thickness.shape.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-L_white.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-R_curv.shape.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-R_desc-cortex_mask.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-R_desc-cortex_mask.label.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-R_inflated.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-R_midthickness.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-R_pial.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-R_space-fsLR_den-32k_midthickness.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-R_space-fsLR_den-32k_pial.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-R_space-fsLR_den-32k_white.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-R_space-fsLR_desc-msmsulc_sphere.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-R_space-fsLR_desc-reg_sphere.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-R_space-fsaverage_desc-reg_sphere.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-R_sphere.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-R_sulc.shape.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-R_thickness.shape.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_hemi-R_white.surf.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_label-CSF_probseg.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_label-GM_probseg.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_label-WM_probseg.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin2009cAsym_desc-brain_mask.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin2009cAsym_desc-brain_mask.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin2009cAsym_desc-preproc_T1w.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin2009cAsym_desc-preproc_T1w.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin2009cAsym_dseg.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin2009cAsym_label-CSF_probseg.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin2009cAsym_label-GM_probseg.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin2009cAsym_label-WM_probseg.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin6Asym_res-2_desc-brain_mask.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin6Asym_res-2_desc-brain_mask.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin6Asym_res-2_desc-preproc_T1w.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin6Asym_res-2_desc-preproc_T1w.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin6Asym_res-2_dseg.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin6Asym_res-2_dseg.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin6Asym_res-2_label-CSF_probseg.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin6Asym_res-2_label-GM_probseg.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-MNI152NLin6Asym_res-2_label-WM_probseg.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-fsLR_den-91k_curv.dscalar.nii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-fsLR_den-91k_curv.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-fsLR_den-91k_sulc.dscalar.nii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-fsLR_den-91k_sulc.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_space-fsLR_den-91k_thickness.dscalar.nii
                │           │   └── sub-999S0001_ses-EPII801449T1I902451_space-fsLR_den-91k_thickness.json
                │           ├── fmap/
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_fmapid-auto00000_desc-brain_mask.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_fmapid-auto00000_desc-coeff_fieldmap.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_fmapid-auto00000_desc-magnitude_fieldmap.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_fmapid-auto00000_desc-preproc_fieldmap.json
                │           │   └── sub-999S0001_ses-EPII801449T1I902451_fmapid-auto00000_desc-preproc_fieldmap.nii.gz
                │           ├── func/
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-brain_mask.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-brain_mask.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-confounds_timeseries.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-confounds_timeseries.tsv
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-coreg_boldref.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-coreg_boldref.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-hmc_boldref.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-hmc_boldref.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-preproc_bold.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-preproc_bold.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_from-boldref_to-T1w_mode-image_desc-coreg_xfm.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_from-boldref_to-T1w_mode-image_desc-coreg_xfm.txt
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_from-boldref_to-auto00000_mode-image_desc-fmap_xfm.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_from-boldref_to-auto00000_mode-image_desc-fmap_xfm.txt
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_from-orig_to-boldref_mode-image_desc-hmc_xfm.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_from-orig_to-boldref_mode-image_desc-hmc_xfm.txt
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_hemi-L_space-fsaverage5_bold.func.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_hemi-L_space-fsaverage5_bold.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_hemi-L_space-fsnative_bold.func.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_hemi-L_space-fsnative_bold.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_hemi-R_space-fsaverage5_bold.func.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_hemi-R_space-fsaverage5_bold.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_hemi-R_space-fsnative_bold.func.gii
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_hemi-R_space-fsnative_bold.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin2009cAsym_boldref.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin2009cAsym_boldref.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin2009cAsym_desc-brain_mask.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin2009cAsym_desc-brain_mask.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin2009cAsym_desc-preproc_bold.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin2009cAsym_desc-preproc_bold.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_res-2_boldref.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_res-2_boldref.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_res-2_desc-brain_mask.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_res-2_desc-brain_mask.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_res-2_desc-preproc_bold.json
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_res-2_desc-preproc_bold.nii.gz
                │           │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-fsLR_den-91k_bold.dtseries.nii
                │           │   └── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-fsLR_den-91k_bold.json
                │           └── log/
                │               └── <run-id>/
                │                   └── fmriprep.toml
                └── mriqc/
                    ├── .bidsignore
                    ├── dataset_description.json
                    ├── sub-999S0001_ses-EPII801449T1I902451_T1w.html
                    ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_bold.html
                    ├── logs/
                    │   ├── config-<run-id>.toml
                    │   └── mriqc-<run-id>.log
                    └── sub-999S0001/
                        ├── figures/
                        │   ├── sub-999S0001_ses-EPII801449T1I902451_desc-background_T1w.svg
                        │   ├── sub-999S0001_ses-EPII801449T1I902451_desc-zoomed_T1w.svg
                        │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-background_bold.svg
                        │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-carpet_bold.svg
                        │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-mean_bold.svg
                        │   ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-stdev_bold.svg
                        │   └── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-zoomed_bold.svg
                        └── ses-EPII801449T1I902451/
                            ├── anat/
                            │   └── sub-999S0001_ses-EPII801449T1I902451_T1w.json
                            └── func/
                                ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_bold.json
                                ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_timeseries.json
                                └── sub-999S0001_ses-EPII801449T1I902451_task-rest_timeseries.tsv
```

<a id="freesurfer"></a>

## 🟩 FreeSurfer files for the Step 4B example

These trees continue the [Step 4B output](../README.md#output) under `999_S_0001/sessions/EPII801449T1I902451/fmriprep/sourcedata/freesurfer/`. The first directory holds the individual reconstruction. The other two hold reference surfaces. File counts describe this example and can vary with the FreeSurfer version.

### 🟨 sub-999S0001_ses-EPII801449T1I902451 (345 files)

```text
sub-999S0001_ses-EPII801449T1I902451/
├── label/
│   ├── BA_exvivo.ctab
│   ├── BA_exvivo.thresh.ctab
│   ├── aparc.annot.DKTatlas.ctab
│   ├── aparc.annot.a2009s.ctab
│   ├── aparc.annot.ctab
│   ├── lh.BA1_exvivo.label
│   ├── lh.BA1_exvivo.thresh.label
│   ├── lh.BA2_exvivo.label
│   ├── lh.BA2_exvivo.thresh.label
│   ├── lh.BA3a_exvivo.label
│   ├── lh.BA3a_exvivo.thresh.label
│   ├── lh.BA3b_exvivo.label
│   ├── lh.BA3b_exvivo.thresh.label
│   ├── lh.BA44_exvivo.label
│   ├── lh.BA44_exvivo.thresh.label
│   ├── lh.BA45_exvivo.label
│   ├── lh.BA45_exvivo.thresh.label
│   ├── lh.BA4a_exvivo.label
│   ├── lh.BA4a_exvivo.thresh.label
│   ├── lh.BA4p_exvivo.label
│   ├── lh.BA4p_exvivo.thresh.label
│   ├── lh.BA6_exvivo.label
│   ├── lh.BA6_exvivo.thresh.label
│   ├── lh.BA_exvivo.annot
│   ├── lh.BA_exvivo.thresh.annot
│   ├── lh.FG1.mpm.vpnl.label
│   ├── lh.FG2.mpm.vpnl.label
│   ├── lh.FG3.mpm.vpnl.label
│   ├── lh.FG4.mpm.vpnl.label
│   ├── lh.MT_exvivo.label
│   ├── lh.MT_exvivo.thresh.label
│   ├── lh.V1_exvivo.label
│   ├── lh.V1_exvivo.thresh.label
│   ├── lh.V2_exvivo.label
│   ├── lh.V2_exvivo.thresh.label
│   ├── lh.aparc.DKTatlas.annot
│   ├── lh.aparc.a2009s.annot
│   ├── lh.aparc.annot
│   ├── lh.cortex+hipamyg.label
│   ├── lh.cortex.label
│   ├── lh.entorhinal_exvivo.label
│   ├── lh.entorhinal_exvivo.thresh.label
│   ├── lh.hOc1.mpm.vpnl.label
│   ├── lh.hOc2.mpm.vpnl.label
│   ├── lh.hOc3v.mpm.vpnl.label
│   ├── lh.hOc4v.mpm.vpnl.label
│   ├── lh.mpm.vpnl.annot
│   ├── lh.nofix.cortex.label
│   ├── lh.perirhinal_exvivo.label
│   ├── lh.perirhinal_exvivo.thresh.label
│   ├── rh.BA1_exvivo.label
│   ├── rh.BA1_exvivo.thresh.label
│   ├── rh.BA2_exvivo.label
│   ├── rh.BA2_exvivo.thresh.label
│   ├── rh.BA3a_exvivo.label
│   ├── rh.BA3a_exvivo.thresh.label
│   ├── rh.BA3b_exvivo.label
│   ├── rh.BA3b_exvivo.thresh.label
│   ├── rh.BA44_exvivo.label
│   ├── rh.BA44_exvivo.thresh.label
│   ├── rh.BA45_exvivo.label
│   ├── rh.BA45_exvivo.thresh.label
│   ├── rh.BA4a_exvivo.label
│   ├── rh.BA4a_exvivo.thresh.label
│   ├── rh.BA4p_exvivo.label
│   ├── rh.BA4p_exvivo.thresh.label
│   ├── rh.BA6_exvivo.label
│   ├── rh.BA6_exvivo.thresh.label
│   ├── rh.BA_exvivo.annot
│   ├── rh.BA_exvivo.thresh.annot
│   ├── rh.FG1.mpm.vpnl.label
│   ├── rh.FG2.mpm.vpnl.label
│   ├── rh.FG3.mpm.vpnl.label
│   ├── rh.FG4.mpm.vpnl.label
│   ├── rh.MT_exvivo.label
│   ├── rh.MT_exvivo.thresh.label
│   ├── rh.V1_exvivo.label
│   ├── rh.V1_exvivo.thresh.label
│   ├── rh.V2_exvivo.label
│   ├── rh.V2_exvivo.thresh.label
│   ├── rh.aparc.DKTatlas.annot
│   ├── rh.aparc.a2009s.annot
│   ├── rh.aparc.annot
│   ├── rh.cortex+hipamyg.label
│   ├── rh.cortex.label
│   ├── rh.entorhinal_exvivo.label
│   ├── rh.entorhinal_exvivo.thresh.label
│   ├── rh.hOc1.mpm.vpnl.label
│   ├── rh.hOc2.mpm.vpnl.label
│   ├── rh.hOc3v.mpm.vpnl.label
│   ├── rh.hOc4v.mpm.vpnl.label
│   ├── rh.mpm.vpnl.annot
│   ├── rh.nofix.cortex.label
│   ├── rh.perirhinal_exvivo.label
│   └── rh.perirhinal_exvivo.thresh.label
├── mri/
│   ├── T1.mgz
│   ├── antsdn.brain.mgz
│   ├── aparc+aseg.mgz
│   ├── aparc.DKTatlas+aseg.mgz
│   ├── aparc.a2009s+aseg.mgz
│   ├── aseg.auto.mgz
│   ├── aseg.auto_noCCseg.label_intensities.txt
│   ├── aseg.auto_noCCseg.mgz
│   ├── aseg.mgz
│   ├── aseg.presurf.hypos.mgz
│   ├── aseg.presurf.mgz
│   ├── brain.finalsurfs.mgz
│   ├── brain.mgz
│   ├── brainmask.auto.mgz
│   ├── brainmask.mgz
│   ├── ctrl_pts.mgz
│   ├── filled.auto.mgz
│   ├── filled.mgz
│   ├── lh.ribbon.mgz
│   ├── lh.surface.defects.mgz
│   ├── mri_nu_correct.mni.log
│   ├── mri_nu_correct.mni.log.bak
│   ├── norm.mgz
│   ├── nu.mgz
│   ├── orig.mgz
│   ├── orig_nu.mgz
│   ├── rawavg.mgz
│   ├── rh.ribbon.mgz
│   ├── rh.surface.defects.mgz
│   ├── ribbon.mgz
│   ├── segment.dat
│   ├── talairach.label_intensities.txt
│   ├── talairach.log
│   ├── wm.asegedit.mgz
│   ├── wm.mgz
│   ├── wm.seg.mgz
│   ├── wmparc.mgz
│   ├── orig/
│   │   └── 001.mgz
│   └── transforms/
│       ├── cc_up.lta
│       ├── talairach.auto.xfm
│       ├── talairach.auto.xfm.lta
│       ├── talairach.lta
│       ├── talairach.m3z
│       ├── talairach.xfm
│       ├── talairach.xfm.lta
│       ├── talairach_avi.log
│       ├── talairach_avi_QA.log
│       └── talsrcimg_to_711-2C_as_mni_average_305_t4_vox2vox.txt
├── scripts/
│   ├── build-stamp.txt
│   ├── defect2seg.log
│   ├── lastcall.build-stamp.txt
│   ├── patchdir.txt
│   ├── pctsurfcon.log
│   ├── pctsurfcon.log.old
│   ├── ponscc.cut.log
│   ├── recon-all-lh.cmd
│   ├── recon-all-lh.log
│   ├── recon-all-rh.cmd
│   ├── recon-all-rh.log
│   ├── recon-all-status-lh.log
│   ├── recon-all-status-rh.log
│   ├── recon-all-status.log
│   ├── recon-all.cmd
│   ├── recon-all.done
│   ├── recon-all.env
│   ├── recon-all.env.bak
│   ├── recon-all.local-copy
│   ├── recon-all.log
│   ├── recon-config.yaml
│   └── unknown-args.txt
├── stats/
│   ├── aseg.stats
│   ├── brainvol.stats
│   ├── lh.BA_exvivo.stats
│   ├── lh.BA_exvivo.thresh.stats
│   ├── lh.aparc.DKTatlas.stats
│   ├── lh.aparc.a2009s.stats
│   ├── lh.aparc.pial.stats
│   ├── lh.aparc.stats
│   ├── lh.curv.stats
│   ├── lh.w-g.pct.stats
│   ├── rh.BA_exvivo.stats
│   ├── rh.BA_exvivo.thresh.stats
│   ├── rh.aparc.DKTatlas.stats
│   ├── rh.aparc.a2009s.stats
│   ├── rh.aparc.pial.stats
│   ├── rh.aparc.stats
│   ├── rh.curv.stats
│   ├── rh.w-g.pct.stats
│   └── wmparc.stats
├── surf/
│   ├── autodet.gw.stats.lh.dat
│   ├── autodet.gw.stats.rh.dat
│   ├── lh.area
│   ├── lh.area.mid
│   ├── lh.area.pial
│   ├── lh.avg_curv
│   ├── lh.curv
│   ├── lh.curv.pial
│   ├── lh.defect_borders
│   ├── lh.defect_chull
│   ├── lh.defect_labels
│   ├── lh.defects.pointset
│   ├── lh.fsaverage.sphere.reg
│   ├── lh.inflated
│   ├── lh.inflated.H
│   ├── lh.inflated.K
│   ├── lh.inflated.nofix
│   ├── lh.jacobian_white
│   ├── lh.midthickness
│   ├── lh.orig
│   ├── lh.orig.nofix
│   ├── lh.orig.premesh
│   ├── lh.pial
│   ├── lh.pial.T1
│   ├── lh.qsphere.nofix
│   ├── lh.smoothwm
│   ├── lh.smoothwm.BE.crv
│   ├── lh.smoothwm.C.crv
│   ├── lh.smoothwm.FI.crv
│   ├── lh.smoothwm.H.crv
│   ├── lh.smoothwm.K.crv
│   ├── lh.smoothwm.K1.crv
│   ├── lh.smoothwm.K2.crv
│   ├── lh.smoothwm.S.crv
│   ├── lh.smoothwm.nofix
│   ├── lh.sphere
│   ├── lh.sphere.reg
│   ├── lh.sulc
│   ├── lh.thickness
│   ├── lh.volume
│   ├── lh.w-g.pct.mgh
│   ├── lh.white
│   ├── lh.white.H
│   ├── lh.white.K
│   ├── lh.white.preaparc
│   ├── lh.white.preaparc.H
│   ├── lh.white.preaparc.K
│   ├── rh.area
│   ├── rh.area.mid
│   ├── rh.area.pial
│   ├── rh.avg_curv
│   ├── rh.curv
│   ├── rh.curv.pial
│   ├── rh.defect_borders
│   ├── rh.defect_chull
│   ├── rh.defect_labels
│   ├── rh.defects.pointset
│   ├── rh.fsaverage.sphere.reg
│   ├── rh.inflated
│   ├── rh.inflated.H
│   ├── rh.inflated.K
│   ├── rh.inflated.nofix
│   ├── rh.jacobian_white
│   ├── rh.midthickness
│   ├── rh.orig
│   ├── rh.orig.nofix
│   ├── rh.orig.premesh
│   ├── rh.pial
│   ├── rh.pial.T1
│   ├── rh.qsphere.nofix
│   ├── rh.smoothwm
│   ├── rh.smoothwm.BE.crv
│   ├── rh.smoothwm.C.crv
│   ├── rh.smoothwm.FI.crv
│   ├── rh.smoothwm.H.crv
│   ├── rh.smoothwm.K.crv
│   ├── rh.smoothwm.K1.crv
│   ├── rh.smoothwm.K2.crv
│   ├── rh.smoothwm.S.crv
│   ├── rh.smoothwm.nofix
│   ├── rh.sphere
│   ├── rh.sphere.reg
│   ├── rh.sulc
│   ├── rh.thickness
│   ├── rh.volume
│   ├── rh.w-g.pct.mgh
│   ├── rh.white
│   ├── rh.white.H
│   ├── rh.white.K
│   ├── rh.white.preaparc
│   ├── rh.white.preaparc.H
│   └── rh.white.preaparc.K
└── touch/
    ├── apas2aseg.touch
    ├── asegmerge.touch
    ├── ca_label.touch
    ├── ca_normalize.touch
    ├── ca_register.touch
    ├── conform.touch
    ├── cortical_ribbon.touch
    ├── em_register.touch
    ├── fill.touch
    ├── inorm1.touch
    ├── inorm2.touch
    ├── lh.aparc.touch
    ├── lh.aparc2.touch
    ├── lh.aparcstats.touch
    ├── lh.aparcstats2.touch
    ├── lh.aparcstats3.touch
    ├── lh.autodet.gw.stats.touch
    ├── lh.avgcurv.touch
    ├── lh.cortex+hipamyg.touch
    ├── lh.cortex.touch
    ├── lh.curvstats.touch
    ├── lh.inflate.H.K.touch
    ├── lh.inflate1.touch
    ├── lh.inflate2.touch
    ├── lh.jacobian_white.touch
    ├── lh.pctsurfcon.touch
    ├── lh.pial.touch
    ├── lh.qsphere.touch
    ├── lh.smoothwm1.touch
    ├── lh.smoothwm2.touch
    ├── lh.sphmorph.touch
    ├── lh.sphreg.touch
    ├── lh.tessellate.touch
    ├── lh.topofix.touch
    ├── lh.white.H.K.touch
    ├── lh.white.preaparc.touch
    ├── lh.white.touch
    ├── nu.touch
    ├── relabelhypos.touch
    ├── rh.aparc.touch
    ├── rh.aparc2.touch
    ├── rh.aparcstats.touch
    ├── rh.aparcstats2.touch
    ├── rh.aparcstats3.touch
    ├── rh.autodet.gw.stats.touch
    ├── rh.avgcurv.touch
    ├── rh.cortex+hipamyg.touch
    ├── rh.cortex.touch
    ├── rh.curvstats.touch
    ├── rh.inflate.H.K.touch
    ├── rh.inflate1.touch
    ├── rh.inflate2.touch
    ├── rh.jacobian_white.touch
    ├── rh.pctsurfcon.touch
    ├── rh.pial.touch
    ├── rh.qsphere.touch
    ├── rh.smoothwm1.touch
    ├── rh.smoothwm2.touch
    ├── rh.sphmorph.touch
    ├── rh.sphreg.touch
    ├── rh.tessellate.touch
    ├── rh.topofix.touch
    ├── rh.white.H.K.touch
    ├── rh.white.preaparc.touch
    ├── rh.white.touch
    ├── segstats.touch
    ├── talairach.touch
    ├── wmaparc.stats.touch
    └── wmsegment.touch
```

### 🟨 fsaverage (312 files)

```text
fsaverage/
├── label/
│   ├── Yeo_Brainmap_fsaverage_README
│   ├── lh.BA1_exvivo.label
│   ├── lh.BA1_exvivo.thresh.label
│   ├── lh.BA2_exvivo.label
│   ├── lh.BA2_exvivo.thresh.label
│   ├── lh.BA3a_exvivo.label
│   ├── lh.BA3a_exvivo.thresh.label
│   ├── lh.BA3b_exvivo.label
│   ├── lh.BA3b_exvivo.thresh.label
│   ├── lh.BA44_exvivo.label
│   ├── lh.BA44_exvivo.thresh.label
│   ├── lh.BA45_exvivo.label
│   ├── lh.BA45_exvivo.thresh.label
│   ├── lh.BA4a_exvivo.label
│   ├── lh.BA4a_exvivo.thresh.label
│   ├── lh.BA4p_exvivo.label
│   ├── lh.BA4p_exvivo.thresh.label
│   ├── lh.BA6_exvivo.label
│   ├── lh.BA6_exvivo.thresh.label
│   ├── lh.FG1.mpm.vpnl.label
│   ├── lh.FG2.mpm.vpnl.label
│   ├── lh.FG3.mpm.vpnl.label
│   ├── lh.FG4.mpm.vpnl.label
│   ├── lh.MT_exvivo.label
│   ├── lh.MT_exvivo.thresh.label
│   ├── lh.Medial_wall.label
│   ├── lh.PALS_B12.labels.gii
│   ├── lh.PALS_B12_Brodmann.annot
│   ├── lh.PALS_B12_Lobes.annot
│   ├── lh.PALS_B12_OrbitoFrontal.annot
│   ├── lh.PALS_B12_Visuotopic.annot
│   ├── lh.V1_exvivo.label
│   ├── lh.V1_exvivo.thresh.label
│   ├── lh.V2_exvivo.label
│   ├── lh.V2_exvivo.thresh.label
│   ├── lh.Yeo2011_17NetworksConfidence_N1000.mgz
│   ├── lh.Yeo2011_17Networks_N1000.annot
│   ├── lh.Yeo2011_7NetworksConfidence_N1000.mgz
│   ├── lh.Yeo2011_7Networks_N1000.annot
│   ├── lh.Yeo_Brainmap_10Comp_PrActGivenComp.mgz
│   ├── lh.Yeo_Brainmap_10to14Comp_Flexibility.mgz
│   ├── lh.Yeo_Brainmap_10to14Comp_Specialization.mgz
│   ├── lh.Yeo_Brainmap_10to14Comp_SpecializationROI.mgz
│   ├── lh.Yeo_Brainmap_10to14Comp_TopSpecializationComp.csv
│   ├── lh.Yeo_Brainmap_11Comp_PrActGivenComp.mgz
│   ├── lh.Yeo_Brainmap_12Comp_PrActGivenComp.mgz
│   ├── lh.Yeo_Brainmap_13Comp_PrActGivenComp.mgz
│   ├── lh.Yeo_Brainmap_14Comp_PrActGivenComp.mgz
│   ├── lh.aparc.a2005s.annot
│   ├── lh.aparc.a2009s.annot
│   ├── lh.aparc.annot
│   ├── lh.aparc.label
│   ├── lh.cortex.label
│   ├── lh.entorhinal_exvivo.label
│   ├── lh.entorhinal_exvivo.thresh.label
│   ├── lh.hOc1.mpm.vpnl.label
│   ├── lh.hOc2.mpm.vpnl.label
│   ├── lh.hOc3v.mpm.vpnl.label
│   ├── lh.hOc4v.mpm.vpnl.label
│   ├── lh.high-myelin.label
│   ├── lh.oasis.chubs.annot
│   ├── lh.oasis.chubs.ifc.label
│   ├── lh.oasis.chubs.ipc.label
│   ├── lh.oasis.chubs.ips.label
│   ├── lh.oasis.chubs.lateraltemporal.label
│   ├── lh.oasis.chubs.medialpfc.label
│   ├── lh.oasis.chubs.mtl.label
│   ├── lh.oasis.chubs.retrosplenial.label
│   ├── lh.oasis.chubs.tp.label
│   ├── lh.perirhinal_exvivo.label
│   ├── lh.perirhinal_exvivo.thresh.label
│   ├── rh.BA1_exvivo.label
│   ├── rh.BA1_exvivo.thresh.label
│   ├── rh.BA2_exvivo.label
│   ├── rh.BA2_exvivo.thresh.label
│   ├── rh.BA3a_exvivo.label
│   ├── rh.BA3a_exvivo.thresh.label
│   ├── rh.BA3b_exvivo.label
│   ├── rh.BA3b_exvivo.thresh.label
│   ├── rh.BA44_exvivo.label
│   ├── rh.BA44_exvivo.thresh.label
│   ├── rh.BA45_exvivo.label
│   ├── rh.BA45_exvivo.thresh.label
│   ├── rh.BA4a_exvivo.label
│   ├── rh.BA4a_exvivo.thresh.label
│   ├── rh.BA4p_exvivo.label
│   ├── rh.BA4p_exvivo.thresh.label
│   ├── rh.BA6_exvivo.label
│   ├── rh.BA6_exvivo.thresh.label
│   ├── rh.FG1.mpm.vpnl.label
│   ├── rh.FG2.mpm.vpnl.label
│   ├── rh.FG3.mpm.vpnl.label
│   ├── rh.FG4.mpm.vpnl.label
│   ├── rh.MT_exvivo.label
│   ├── rh.MT_exvivo.thresh.label
│   ├── rh.Medial_wall.label
│   ├── rh.PALS_B12.labels.gii
│   ├── rh.PALS_B12_Brodmann.annot
│   ├── rh.PALS_B12_Lobes.annot
│   ├── rh.PALS_B12_OrbitoFrontal.annot
│   ├── rh.PALS_B12_Visuotopic.annot
│   ├── rh.V1_exvivo.label
│   ├── rh.V1_exvivo.thresh.label
│   ├── rh.V2_exvivo.label
│   ├── rh.V2_exvivo.thresh.label
│   ├── rh.Yeo2011_17NetworksConfidence_N1000.mgz
│   ├── rh.Yeo2011_17Networks_N1000.annot
│   ├── rh.Yeo2011_7NetworksConfidence_N1000.mgz
│   ├── rh.Yeo2011_7Networks_N1000.annot
│   ├── rh.Yeo_Brainmap_10Comp_PrActGivenComp.mgz
│   ├── rh.Yeo_Brainmap_10to14Comp_Flexibility.mgz
│   ├── rh.Yeo_Brainmap_10to14Comp_Specialization.mgz
│   ├── rh.Yeo_Brainmap_10to14Comp_SpecializationROI.mgz
│   ├── rh.Yeo_Brainmap_10to14Comp_TopSpecializationComp.csv
│   ├── rh.Yeo_Brainmap_11Comp_PrActGivenComp.mgz
│   ├── rh.Yeo_Brainmap_12Comp_PrActGivenComp.mgz
│   ├── rh.Yeo_Brainmap_13Comp_PrActGivenComp.mgz
│   ├── rh.Yeo_Brainmap_14Comp_PrActGivenComp.mgz
│   ├── rh.aparc.a2005s.annot
│   ├── rh.aparc.a2009s.annot
│   ├── rh.aparc.annot
│   ├── rh.aparc.label
│   ├── rh.cortex.label
│   ├── rh.entorhinal_exvivo.label
│   ├── rh.entorhinal_exvivo.thresh.label
│   ├── rh.hOc1.mpm.vpnl.label
│   ├── rh.hOc2.mpm.vpnl.label
│   ├── rh.hOc3v.mpm.vpnl.label
│   ├── rh.hOc4v.mpm.vpnl.label
│   ├── rh.high-myelin.label
│   ├── rh.oasis.chubs.annot
│   ├── rh.oasis.chubs.ifc.label
│   ├── rh.oasis.chubs.ipc.label
│   ├── rh.oasis.chubs.ips.label
│   ├── rh.oasis.chubs.lateraltemporal.label
│   ├── rh.oasis.chubs.medialpfc.label
│   ├── rh.oasis.chubs.mtl.label
│   ├── rh.oasis.chubs.retrosplenial.label
│   ├── rh.oasis.chubs.tp.label
│   ├── rh.perirhinal_exvivo.label
│   └── rh.perirhinal_exvivo.thresh.label
├── mri/
│   ├── T1.mgz
│   ├── aparc+aseg.mgz
│   ├── aparc.a2005s+aseg.mgz
│   ├── aparc.a2009s+aseg.mgz
│   ├── aseg.mgz
│   ├── brain.mgz
│   ├── brainmask.mgz
│   ├── lh.ribbon.mgz
│   ├── mni305.cor.mgz
│   ├── orig.mgz
│   ├── p.aseg.mgz
│   ├── rh.ribbon.mgz
│   ├── ribbon.mgz
│   ├── subcort.mask.1mm.README
│   ├── subcort.mask.1mm.mgz
│   ├── subcort.prob.log
│   ├── subcort.prob.mgz
│   └── transforms/
│       ├── reg.mni152.2mm.dat
│       └── talairach.xfm
├── mri.2mm/
│   ├── README
│   ├── T1.mgz
│   ├── aseg.mgz
│   ├── brain.mgz
│   ├── brainmask.mgz
│   ├── mni305.cor.mgz
│   ├── orig.mgz
│   ├── reg.2mm.dat
│   ├── reg.2mm.mni152.dat
│   ├── subcort.mask.mgz
│   └── subcort.prob.mgz
├── scripts/
│   ├── build-stamp.txt
│   ├── cvs_log_pre_31May2011.txt
│   ├── fix-surf7.log
│   ├── make_average_surface.log
│   ├── make_average_volume.log
│   ├── mris_inflate.log
│   ├── mris_inflate_lh.log
│   ├── mris_inflate_rh.log
│   ├── recon-all-status.log
│   ├── recon-all.cmd
│   ├── recon-all.done
│   ├── recon-all.env
│   ├── recon-all.env.bak
│   ├── recon-all.local-copy
│   ├── recon-all.log
│   ├── surfreg.fsaverage_sym.lh.log
│   └── surfreg.fsaverage_sym.rh.log
├── surf/
│   ├── lh.area
│   ├── lh.avg_curv
│   ├── lh.avg_sulc
│   ├── lh.avg_thickness
│   ├── lh.cortex.patch.3d
│   ├── lh.cortex.patch.flat
│   ├── lh.curv
│   ├── lh.fsaverage_sym.sphere.reg
│   ├── lh.inflated
│   ├── lh.inflated.H
│   ├── lh.inflated.K
│   ├── lh.inflated_avg
│   ├── lh.inflated_pre
│   ├── lh.orig
│   ├── lh.orig.avg.area.mgh
│   ├── lh.orig_avg
│   ├── lh.pial
│   ├── lh.pial.avg.area.mgh
│   ├── lh.pial_avg
│   ├── lh.pial_semi_inflated
│   ├── lh.smoothwm
│   ├── lh.sphere
│   ├── lh.sphere.reg
│   ├── lh.sphere.reg.avg
│   ├── lh.sulc
│   ├── lh.thickness
│   ├── lh.white
│   ├── lh.white.avg.area.mgh
│   ├── lh.white_avg
│   ├── lh.white_avg.H
│   ├── lh.white_avg.K
│   ├── mris_preproc.surface.lh.log
│   ├── mris_preproc.surface.rh.log
│   ├── rh.area
│   ├── rh.avg_curv
│   ├── rh.avg_sulc
│   ├── rh.avg_thickness
│   ├── rh.cortex.patch.3d
│   ├── rh.cortex.patch.flat
│   ├── rh.curv
│   ├── rh.fsaverage_sym.sphere.reg
│   ├── rh.inflated
│   ├── rh.inflated.H
│   ├── rh.inflated.K
│   ├── rh.inflated_avg
│   ├── rh.inflated_pre
│   ├── rh.orig
│   ├── rh.orig.avg.area.mgh
│   ├── rh.orig_avg
│   ├── rh.pial
│   ├── rh.pial.avg.area.mgh
│   ├── rh.pial_avg
│   ├── rh.pial_semi_inflated
│   ├── rh.smoothwm
│   ├── rh.sphere
│   ├── rh.sphere.reg
│   ├── rh.sphere.reg.avg
│   ├── rh.sulc
│   ├── rh.thickness
│   ├── rh.white
│   ├── rh.white.avg.area.mgh
│   ├── rh.white_avg
│   ├── rh.white_avg.H
│   └── rh.white_avg.K
└── xhemi/
    ├── lrrev.pure.register.dat
    ├── lrrev.register.dat
    ├── xhemireg.lh.log
    ├── xhemireg.rh.log
    ├── label/
    │   ├── lh.aparc.a2009s.annot
    │   ├── lh.aparc.annot
    │   ├── lh.cortex.label
    │   ├── rh.aparc.a2009s.annot
    │   ├── rh.aparc.annot
    │   └── rh.cortex.label
    ├── mri/
    │   ├── T1.mgz
    │   ├── aparc+aseg.mgz
    │   ├── aseg.mgz
    │   ├── brain.mgz
    │   ├── brainmask.mgz
    │   ├── mri_nu_correct.mni.log
    │   ├── orig.mgz
    │   ├── orig_nu.mgz
    │   └── transforms/
    │       ├── talairach.auto.xfm
    │       ├── talairach.xfm
    │       ├── talairach_avi.log
    │       └── talsrcimg_to_711-2C_as_mni_average_305_t4_vox2vox.txt
    ├── scripts/
    │   ├── build-stamp.txt
    │   ├── lastcall.build-stamp.txt
    │   ├── patchdir.txt
    │   ├── recon-all-status.log
    │   ├── recon-all.cmd
    │   ├── recon-all.done
    │   ├── recon-all.env
    │   ├── recon-all.local-copy
    │   ├── recon-all.log
    │   ├── surfreg.fsaverage_sym.lh.log
    │   └── surfreg.fsaverage_sym.rh.log
    ├── surf/
    │   ├── lh.area
    │   ├── lh.curv
    │   ├── lh.fsaverage_sym.sphere.reg
    │   ├── lh.inflated
    │   ├── lh.inflated.H
    │   ├── lh.inflated.K
    │   ├── lh.orig
    │   ├── lh.pial
    │   ├── lh.smoothwm
    │   ├── lh.sphere
    │   ├── lh.sulc
    │   ├── lh.thickness
    │   ├── lh.white
    │   ├── rh.area
    │   ├── rh.curv
    │   ├── rh.fsaverage_sym.sphere.reg
    │   ├── rh.inflated
    │   ├── rh.inflated.H
    │   ├── rh.inflated.K
    │   ├── rh.orig
    │   ├── rh.pial
    │   ├── rh.smoothwm
    │   ├── rh.sphere
    │   ├── rh.sulc
    │   ├── rh.thickness
    │   └── rh.white
    └── touch/
        └── talairach.touch
```

### 🟨 fsaverage5 (117 files)

```text
fsaverage5/
├── lh.reg.template.tif
├── rh.reg.template.tif
├── label/
│   ├── lh.BA1_exvivo.label
│   ├── lh.BA2_exvivo.label
│   ├── lh.BA3a_exvivo.label
│   ├── lh.BA3b_exvivo.label
│   ├── lh.BA44_exvivo.label
│   ├── lh.BA45_exvivo.label
│   ├── lh.BA4a_exvivo.label
│   ├── lh.BA4p_exvivo.label
│   ├── lh.BA6_exvivo.label
│   ├── lh.MT_exvivo.label
│   ├── lh.Medial_wall.label
│   ├── lh.V1_exvivo.label
│   ├── lh.V2_exvivo.label
│   ├── lh.Yeo2011_17NetworksConfidence_N1000.mgz
│   ├── lh.Yeo2011_17Networks_N1000.annot
│   ├── lh.Yeo2011_7NetworksConfidence_N1000.mgz
│   ├── lh.Yeo2011_7Networks_N1000.annot
│   ├── lh.aparc.a2009s.annot
│   ├── lh.aparc.annot
│   ├── lh.cortex.label
│   ├── lh.invivo.MT.logodds.mgz
│   ├── rh.BA1_exvivo.label
│   ├── rh.BA2_exvivo.label
│   ├── rh.BA3a_exvivo.label
│   ├── rh.BA3b_exvivo.label
│   ├── rh.BA44_exvivo.label
│   ├── rh.BA45_exvivo.label
│   ├── rh.BA4a_exvivo.label
│   ├── rh.BA4p_exvivo.label
│   ├── rh.BA6_exvivo.label
│   ├── rh.MT_exvivo.label
│   ├── rh.Medial_wall.label
│   ├── rh.V1_exvivo.label
│   ├── rh.V2_exvivo.label
│   ├── rh.Yeo2011_17NetworksConfidence_N1000.mgz
│   ├── rh.Yeo2011_17Networks_N1000.annot
│   ├── rh.Yeo2011_7NetworksConfidence_N1000.mgz
│   ├── rh.Yeo2011_7Networks_N1000.annot
│   ├── rh.aparc.a2009s.annot
│   ├── rh.aparc.annot
│   ├── rh.cortex.label
│   └── rh.invivo.MT.logodds.mgz
├── mri/
│   ├── T1.mgz
│   ├── aseg.mgz
│   ├── brain.mgz
│   ├── brainmask.mgz
│   ├── mni305.cor.mgz
│   ├── orig.mgz
│   ├── p.aseg.mgz
│   └── transforms/
│       └── talairach.xfm
├── scripts/
│   ├── make_average_surface.log
│   └── make_average_volume.log
├── stats/
│   ├── subject.aseg.mean.stats
│   ├── subject.aseg.volume.stats
│   ├── subject.lh.aparc.area.stats
│   ├── subject.lh.aparc.thickness.stats
│   └── subject.lh.aparc.volume.stats
└── surf/
    ├── .xdebug_tksurfer
    ├── lh.MT.possible.flat.patch
    ├── lh.area
    ├── lh.avg_curv
    ├── lh.avg_sulc
    ├── lh.avg_thickness
    ├── lh.curv
    ├── lh.inflated
    ├── lh.inflated-from-fsaverage
    ├── lh.inflated_avg
    ├── lh.orig
    ├── lh.orig.avg.area.mgh
    ├── lh.orig_avg
    ├── lh.pial
    ├── lh.pial.avg.area.mgh
    ├── lh.pial_avg
    ├── lh.smoothwm
    ├── lh.sphere
    ├── lh.sphere.reg
    ├── lh.sphere.reg.avg
    ├── lh.sulc
    ├── lh.thickness
    ├── lh.white
    ├── lh.white.avg.area.mgh
    ├── lh.white_avg
    ├── lh.white_avg.H
    ├── lh.white_avg.K
    ├── mris_preproc.surface.lh.log
    ├── mris_preproc.surface.lh.log.bak
    ├── mris_preproc.surface.rh.log
    ├── mris_preproc.surface.rh.log.bak
    ├── rh.MT.possible.flat.patch
    ├── rh.area
    ├── rh.avg_curv
    ├── rh.avg_sulc
    ├── rh.avg_thickness
    ├── rh.curv
    ├── rh.inflated
    ├── rh.inflated-from-fsaverage
    ├── rh.inflated_avg
    ├── rh.orig
    ├── rh.orig.avg.area.mgh
    ├── rh.orig_avg
    ├── rh.pial
    ├── rh.pial.avg.area.mgh
    ├── rh.pial_avg
    ├── rh.smoothwm
    ├── rh.sphere
    ├── rh.sphere.reg
    ├── rh.sphere.reg.avg
    ├── rh.sulc
    ├── rh.thickness
    ├── rh.white
    ├── rh.white.avg.area.mgh
    ├── rh.white_avg
    ├── rh.white_avg.H
    ├── rh.white_avg.K
    └── surfer.log
```

<a id="step5-tree"></a>

## 🟩 Step 5 · XCP-D

This example follows the same visit through one successful XCP-D run with the default NIfTI and 4S256Parcels settings. The run key ends in a hash of the run identity. The tree shows the files used for QC and export. XCP-D can also write figures, logs, sidecars and other derivatives. The location of `xcp_d.toml` can vary. [Print your full tree](#local-tree) with `STEP_NAME="Step05_postprocessing-XCP-D"`.

```text
$ADNI_WORK_DIR/
└── Step05_postprocessing-XCP-D/
    └── 999_S_0001/
        ├── .execution/Step05/
        │   ├── output.json
        │   ├── xcpd.json
        │   ├── processed-pairs.json
        │   ├── resources/
        │   ├── results/
        │   ├── derivatives/
        │   └── work/
        ├── 999_S_0001_postprocessing.json
        └── sessions/
            └── EPII801449T1I902451/
                ├── archive_ready.json
                ├── pre_qc.json
                └── runs/
                    └── sub-999S0001_ses-EPII801449T1I902451_task-rest-8cc784e232/
                        └── xcp_d/
                            ├── dataset_description.json
                            ├── sub-999S0001.html
                            ├── sub-999S0001_ses-EPII801449T1I902451_executive_summary.html
                            ├── xcp_d.toml
                            ├── sourcedata/
                            │   └── atlases/
                            │       └── tpl-MNI152NLin6Asym/
                            │           └── tpl-MNI152NLin6Asym_atlas-4S256Parcels_dseg.tsv
                            └── sub-999S0001/
                                └── ses-EPII801449T1I902451/
                                    └── func/
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-linc_qc.tsv
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_desc-preproc_design.tsv
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_motion.tsv
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_outliers.tsv
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_atlas-4S256Parcels_stat-alff_bold.tsv
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_atlas-4S256Parcels_stat-coverage_bold.tsv
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_atlas-4S256Parcels_stat-mean_timeseries.tsv
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_atlas-4S256Parcels_stat-pearsoncorrelation_relmat.tsv
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_atlas-4S256Parcels_stat-reho_bold.tsv
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_desc-denoised_bold.nii.gz
                                        ├── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_stat-alff_boldmap.nii.gz
                                        └── sub-999S0001_ses-EPII801449T1I902451_task-rest_space-MNI152NLin6Asym_stat-reho_boldmap.nii.gz
```
