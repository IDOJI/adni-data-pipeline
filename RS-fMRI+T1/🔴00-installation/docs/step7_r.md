# 🟥 Step 7 · R and Rscript

## 🟩 Install R

Install R for cohort MRIQC flags. The same `Rscript` executable handles [RDS exports](step8_rds.md).

- macOS — use the [CRAN installer](https://cran.r-project.org/bin/macosx/) for your processor.
- Ubuntu or Debian — run `sudo apt update && sudo apt install r-base r-base-dev` in the study terminal.
- Windows — install R inside your WSL 2 distribution. For Ubuntu, use the command above.

## 🟩 Check the command

```sh
command -v Rscript &&
Rscript --version
```

Once the terminal shows the path and version, install the [Step 7 R packages](step7_r_packages.md).
