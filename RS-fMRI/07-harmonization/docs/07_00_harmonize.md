# 07 · Adjust for scanner differences

```sh
python 07-harmonization/code/07_00_harmonize.py "$STUDY" audit
# Review decisions.tsv and batch_design.tsv before fitting.
python 07-harmonization/code/07_00_harmonize.py "$STUDY" fit
```

Supply the final imaging and clinical decisions from stage 06 and `review/scanners.tsv`. The audit selects one scan per person and requires at least five participants in each of two or more scanner groups. Read original and adjusted measurements in `$STUDY/04-harmonization/fit/fc.npz`. [Scanner table and model](07_01_fit_fc_harmonization.md)

## Scripts

<a id="script-origins"></a>

<!-- scripts -->
| Order | Code | Task | Input | Output | Source |
|---|---|---|---|---|---|
| 07.00 | [07_00_harmonize.py](../code/07_00_harmonize.py) | Audit or fit scanner harmonization for eligible FC matrices. | Final inclusion and scanner map | Cohort audit or adjusted FC | Project |
| 07.01 | [07_01_harmonize_cohort.py](../code/fc_harmonization/07_01_harmonize_cohort.py) | Build the eligible cohort and run ComBat. | Verified FC and covariates | Fit outputs and audit | Project |
| 07.02 | [07_02_connectome.py](../code/fc_harmonization/07_02_connectome.py) | Read verified labelled 4S256 Pearson matrices. | FC matrices and atlas labels | Aligned edges | Project |
| 07.03 | [07_03_combat_model.py](../code/fc_harmonization/07_03_combat_model.py) | Fit cross-sectional ComBat and summarize diagnostics. | Edges, scanner and covariates | Adjusted edges and diagnostics | Project |
<!-- /scripts -->

[All stage guides](./)
