# 🟥 Step 7 · R packages for cohort MRIQC

## 🟩 Install the packages

After [installing R](step7_r.md), run this from `RS-fMRI+T1/`. The cohort script uses tidyverse for tables, ggrain, shadowtext and patchwork for plots, and rrobot for outlier detection.

```sh
mkdir -p .R-library &&
R_LIBS_USER="$PWD/.R-library" Rscript --vanilla -e '
  packages <- c("tidyverse", "ggrain", "shadowtext", "patchwork", "rrobot")
  install.packages(packages, lib = Sys.getenv("R_LIBS_USER"), repos = "https://cloud.r-project.org")
'
```

## 🟩 Check the seeded fit

The [Step 7 runner](../../support/workflow/_00_19_iqm_seeded.py) searches `.R-library/seeded/` first when it exists, then `.R-library/`. Check the packages in that order. The [fixed seed policy](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/docs/03_01_fixed_seed_settings.md) requires `iso_seed` in `rrobot::SHASH_out`.

```sh
R_LIBS_USER="$PWD/.R-library/seeded:$PWD/.R-library" Rscript --vanilla -e '
  packages <- c("tidyverse", "ggrain", "shadowtext", "patchwork", "rrobot")
  stopifnot(all(vapply(packages, requireNamespace, logical(1), quietly = TRUE)),
            "iso_seed" %in% names(formals(rrobot::SHASH_out)))
  print(packageVersion("rrobot"))
'
```

A version number confirms the checks passed. If the check fails, inspect the package installation messages and the version of `rrobot` in the first library. Continue to [Step 7](../../🔴07-quality-control/README.md) after the check passes.
