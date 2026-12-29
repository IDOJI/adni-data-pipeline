# Choosing a volume atlas

XCP-D already computes 4S256 regional signals and connectivity. For another parcellation, use the [optional extractor](04_06_extract_regional_timeseries.md) on reviewed BOLD.

## Match the template

Choose the exact template space in the BOLD filename. The sessionwise XCP-D profile uses `MNI152NLin6Asym`. The [volume profile](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_06_run_volume_profile.md) uses `MNI152NLin2009cAsym`. Matching dimensions and affines alone cannot establish registration. Grid resampling requires a shared template.

The extractor supports discrete volume labels. CIFTI, fsLR, fsaverage, probabilistic maps and coordinate spheres require separate validated methods.

## Install a source

From `RS-fMRI+T1/`, list matching [catalog](../code/atlas_bold/catalog.json) entries, then install the selected source. This example uses CBIG.

```sh
atlas_code=🔴05-postprocessing-XCP-D/code/atlas_bold
python "$atlas_code/_04_11_extract_atlas_signals.py" list --space MNI152NLin6Asym --source CBIG
python "$atlas_code/_04_07_atlas_sources.py" install --source CBIG
python "$atlas_code/_04_07_atlas_sources.py" status --source CBIG
```

The catalog lists source and expected label counts. Check `pinned_clean` before extraction. Source checkout uses the commits and sparse patterns in [sources.lock.json](../code/atlas_bold/sources.lock.json) under `code/atlas_bold/01_sources/`. For TemplateFlow, [fetch the label files](04_04_cache_public_atlases.md) separately.

| Source | Purpose | Pin and payload policy |
|---|---|---|
| Neuroparc | Standardized human label images and source metadata | Pinned commit. Preserve MNI152NLin6 as the exact space. |
| CBIG | Author-distributed Schaefer volume variants | Pinned commit. Sparse checkout of reviewed MNI parcellations and metadata. |
| Nilearn | Fetcher/masker source reference | Pinned commit. Install the runtime independently. |
| TemplateFlow | Exact template identities and associated atlases | Archive and nested MNI6Asym/2009cAsym commits. Fetch and verify label files separately. |

## Review a source update

Change the pin on a test branch. Review licenses, metadata and observed versus expected labels. Rebuild the catalog to a new path with `python "$atlas_code/04_08_atlas_catalog.py" --output /ABS/new-catalog.json`. Repeat synthetic and actual-atlas tests. Review registration separately. Keep private BOLD, IDs, time series and execution files outside Git. Public validation records aggregate counts only.

## Evidence

- [Neuroparc repository and atlas metadata](https://github.com/neurodata/neuroparc).
- [CBIG Schaefer distribution](https://github.com/ThomasYeoLab/CBIG/tree/master/stable_projects/brain_parcellation/Schaefer2018_LocalGlobal).
- [Nilearn dataset documentation](https://nilearn.github.io/stable/modules/datasets.html).
- [TemplateFlow client and lazy data loading](https://www.templateflow.org/usage/client/).
- [TemplateFlow MNI6Asym description](https://github.com/templateflow/tpl-MNI152NLin6Asym).
