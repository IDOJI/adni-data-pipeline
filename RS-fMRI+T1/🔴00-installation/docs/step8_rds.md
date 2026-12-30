# 🟥 Step 8 · Rscript for RDS

## 🟩 Check Rscript

The `--format rds` option uses base R to write and read back `analysis.rds`. Reuse [R from Step 7](step7_r.md) or follow that guide to install it on an export computer.

```sh
command -v Rscript &&
Rscript --vanilla -e 'print(R.version.string)'
```

Once the terminal prints the version, choose RDS in the [export guide](../../🔴08-export/docs/05_01_load_analysis_outputs.md).
