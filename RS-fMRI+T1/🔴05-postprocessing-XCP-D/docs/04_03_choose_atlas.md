# Choosing a volume atlas

For an atlas beyond 4S256, [extract signals](04_06_extract_regional_timeseries.md) from reviewed BOLD.

## Match the template

Match the BOLD template exactly (`MNI152NLin6Asym` for sessionwise XCP-D). Verify registration before resampling.

The extractor supports discrete volume labels. CIFTI, fsLR, fsaverage, probabilistic maps and coordinate spheres require separate validated methods.

## Install a source

From `RS-fMRI+T1/`, list matching [catalog](../code/atlas_bold/catalog.json) entries, then install the selected source. This example uses CBIG.

```sh
atlas_code=🔴05-postprocessing-XCP-D/code/optional/atlas_bold
python "$atlas_code/04_11_extract_atlas_signals.py" list --space MNI152NLin6Asym --source CBIG
python "$atlas_code/04_07_atlas_sources.py" install --source CBIG
python "$atlas_code/04_07_atlas_sources.py" status --source CBIG
```

Check label counts and `pinned_clean` against [sources.lock.json](../code/atlas_bold/sources.lock.json). [Fetch TemplateFlow labels](04_04_cache_public_atlases.md) separately.

| Source | Purpose | Pin and payload policy |
|---|---|---|
| Neuroparc | Standardized human label images and source metadata | Pinned commit. Preserve MNI152NLin6 as the exact space. |
| CBIG | Author-distributed Schaefer volume variants | Pinned commit. Sparse checkout of reviewed MNI parcellations and metadata. |
| Nilearn | Fetcher/masker source reference | Pinned commit. Install the runtime independently. |
| TemplateFlow | Exact template identities and associated atlases | Archive and nested MNI6Asym/2009cAsym commits. Fetch and verify label files separately. |

## Review a source update

On a test branch, check licenses, metadata and label counts. Run `python "$atlas_code/04_08_atlas_catalog.py" --output /ABS/new-catalog.json`. Repeat synthetic and atlas tests. Review registration separately. Publish aggregate counts only.

## Evidence

- [Neuroparc repository and atlas metadata](https://github.com/neurodata/neuroparc).
- [CBIG Schaefer distribution](https://github.com/ThomasYeoLab/CBIG/tree/master/stable_projects/brain_parcellation/Schaefer2018_LocalGlobal).
- [Nilearn dataset documentation](https://nilearn.github.io/stable/modules/datasets.html).
- [TemplateFlow client and lazy data loading](https://www.templateflow.org/usage/client/).
- [TemplateFlow MNI6Asym description](https://github.com/templateflow/tpl-MNI152NLin6Asym).
