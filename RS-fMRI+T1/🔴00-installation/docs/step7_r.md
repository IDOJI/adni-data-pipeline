# 🟥 Step 7 · R and Rscript

## 🟩 Install R

Install R for cohort MRIQC flags. [Step 8 RDS exports](../../🔴08-export/docs/05_01_load_analysis_outputs.md#choose-a-table-format) use the same `Rscript` executable.

- macOS — use the [CRAN installer](https://cran.r-project.org/bin/macosx/) for your processor.
- Ubuntu or Debian — run `sudo apt update && sudo apt install r-base r-base-dev` in the study terminal.
- Windows — install R inside your WSL 2 distribution. For Ubuntu, use the command above.

## 🟩 Check the command

```sh
command -v Rscript &&
Rscript --version
```

Once the terminal shows the path and version, install the [Step 7 R packages](step7_r_packages.md).
