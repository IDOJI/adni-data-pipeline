# 🟥 Step 4B · Preprocess fMRI

## 🟩 Purpose

Run MRIQC and fMRIPrep on BOLD–T1w pairs.

## 🟩 Input

- [Step 3 BIDS dataset](../../🔴03-bids/README.md#output) with participant mappings. A matching [Step 4A receipt](docs/03_00_preprocess.md#input-paths) selects approved pairs and repaired JSON files.
- [MRIQC and fMRIPrep images](../../🔴00-installation/docs/step4b_mriqc_fmriprep.md) and [FreeSurfer license](../../🔴00-installation/docs/step4b_freesurfer.md) at `$ADNI_WORK_DIR/license.txt`.

<a id="run"></a>

## 🟩 Run 💝

<a id="choose-epi-distortion-correction"></a>
<a id="choose-slice-timing-and-epi-distortion-correction"></a>
<a id="cleanup-work"></a>

### 🟨 Start a run

Start Docker. Replace the first two paths with the full paths to the repository and your study folder. If you renamed the Step 3 folder, set `PREVIOUS_STEP` to its name.

- **Run with defaults** · Paste the entire block into Terminal. Step 4B reads the BOLD–T1w pairs in `Step03_BIDS/` and saves results in `Step04B_preprocessing-fMRIPrep/`. Both corrections are on for a new run. CPU and memory are allocated automatically.
- **Use an option** · Remove only the leading `#` from the line containing that option. Keep `set -- "$@"` and edit the value if needed. Run the entire block.
- **Preview first** · Change `# set -- "$@" --dry-run` to `set -- "$@" --dry-run`. Check the planned jobs, CPUs and GiB per job. Put the `#` back and rerun the block to start processing.

Leave both job options commented for automatic scheduling. Choose at most one cleanup option. **Cleanup permanently deletes work files** for sessions verified and published in this run.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step04B_preprocessing-fMRIPrep"
PREVIOUS_STEP="Step03_BIDS"

(
  set --

  # Preview only
  # set -- "$@" --dry-run

  # Use a different FreeSurfer license
  # set -- "$@" --license "$ADNI_WORK_DIR/license.txt"

  # Disable either correction
  # set -- "$@" --slice-timing-correction off
  # set -- "$@" --epi-correction off

  # Limit total resources
  # set -- "$@" --max-cpus 8
  # set -- "$@" --max-memory-gib 32

  # Automatic by default. Uncomment at most one.
  # set -- "$@" --max-jobs 2
  # set -- "$@" --jobs 2

  # Choose one cleanup scope
  # set -- "$@" --cleanup-fmriprep-work
  # set -- "$@" --cleanup-work

  # Show help and exit
  # set -- "$@" --help

  "$REPO/RS-fMRI+T1/.venv/bin/python" \
    "$REPO/RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py" \
    "$ADNI_WORK_DIR" \
    --bids "$ADNI_WORK_DIR/$PREVIOUS_STEP" \
    --step-dir "$ADNI_WORK_DIR/$STEP_NAME" \
    "$@"
)
```

### 🟨 Choose options

- `--bids` reads the pairs from the Step 3 participant mappings. Step 3 reports unmatched EPIs separately in `Step03_BIDS_❌fail/`.
- `--step-dir` writes to the folder named by `STEP_NAME`. Use the same folder to [resume](docs/03_00_preprocess.md#resume).
- `--dry-run` previews the plan. Uncomment this line alone to see how many pairs Step 4B plans to run at once.
- `--license` uses a different FreeSurfer license file. Replace the example path with yours.
- `--slice-timing-correction off` skips slice timing correction.
- `--epi-correction off` skips SyN distortion correction. You can turn either correction off independently. [Correction settings and Excel table](docs/03_00_preprocess.md#correction-table)
- `--max-cpus 8` limits all jobs together to eight CPUs.
- `--max-memory-gib 32` limits all jobs together to 32 GiB of RAM. Leave both limits commented to [share all available CPUs and the memory budget](docs/03_12_script_reference.md#resource-limits) across jobs.
- `--max-jobs 2` keeps [automatic scheduling](docs/03_12_script_reference.md#resource-limits) and limits it to two pairs at once.
- `--jobs 2` requests two concurrent pairs from the first batch. Choose only one job option.
- `--cleanup-fmriprep-work` deletes only fMRIPrep work files.
- `--cleanup-work` deletes MRIQC and fMRIPrep work files. [Work cleanup](docs/03_00_preprocess.md#cleanup-work)
- `--help` prints the available options and exits.

[Run options and examples](docs/03_11_run_options.md)

<a id="output"></a>

## 🟩 Output

### 🟨 Folder Tree

This example follows one participant and one successful visit from Step 3. The image decision file appears only with direct Step 3 input. The example uses SyN distortion correction, FreeSurfer surfaces and 91k CIFTI output. Correction settings and software versions can change the files. Each participant’s `subject.json` lists the exact relative paths and SHA-256 hashes in `files_sha256`.

```text
$ADNI_WORK_DIR/
└── Step04B_preprocessing-fMRIPrep/
    └── 999_S_0001/
        ├── subject.json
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

[Open the full FreeSurfer trees](docs/03_13_participant_output_tree.md#freesurfer) for the participant, `fsaverage` and `fsaverage5` under `fmriprep/sourcedata/freesurfer/`. In the log paths, `<run-id>` identifies the execution. [Print the complete tree for your participant](docs/03_13_participant_output_tree.md#local-tree) to see the names used in your study.

- New runs create one `<PTID>/` folder per participant under `Step04B_preprocessing-fMRIPrep/`. Check `<PTID>/subject.json` against the plan. Open `fmriprep/sub-<id>.html` to check alignment. Step 5 uses the preprocessed BOLD image and confounds table under `fmriprep/sub-<id>/ses-<pair>/func/`.
- **Step 3** · Check [image decisions](docs/03_00_preprocess.md#epi-correction) in `<PTID>/images/I801449.json`.
  - Direct runs write [`<STEP_NAME>_❌fail/failed_scans.xlsx`](docs/03_00_preprocess.md#missing-metadata-report) beside the output folder only when an enabled correction lacks required metadata.
- **Step 4A** · Follow the receipt in `shared-metadata/imaging/Step04B/cohort.json` to `05.execution-plans.json`. Earlier studies may use `metadata/`.

## 🟩 Next

[Step 5](../../🔴05-postprocessing-XCP-D/README.md)

# 🟥 References

[Guides](docs/) · [Code](code/)
