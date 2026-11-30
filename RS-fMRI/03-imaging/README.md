# 3 · 🧠 Process and check

### Run the tools

Use the verified pairs from step 2. Run this on macOS, Linux, or in a WSL 2 terminal on Windows. It needs Docker, a FreeSurfer license, a populated TemplateFlow cache and a study folder that supports symbolic links. [Imaging setup](../support/docs/installation.md#paths-for-a-manual-run) · [Setup by operating system](../support/docs/platform_execution.md)

Set `BIDS` to the same BIDS folder you verified in step 2. If you saved it elsewhere, replace the example value with that path.

```sh
cd "/absolute/path/to/adni-data-pipeline/RS-fMRI"
source .venv/bin/activate
export STUDY="/absolute/path/to/my ADNI study"
export BIDS="$STUDY/02-bids/rawdata"

python 03-imaging/run.py "$STUDY" run --bids "$BIDS"
```

The command checks this folder against the step 2 binding receipt before starting Docker. If you used `--binding-dir` in step 2, add `--binding "/path/to/07.binding-receipt.json"` for that receipt.

If Docker is unavailable, `run` requests startup for the local engine and waits up to 3 minutes for it to respond. On Linux, the engine must be startable by your account through systemd for automatic startup. An available engine is used immediately.

MRIQC measures image quality. fMRIPrep lines up the brain images. XCP-D reduces noise and measures connections between brain regions.

### CPU and memory

New studies use the CPU and memory available to Docker. The script prints its allocation and saves it in `03-imaging/resources.json` under the study folder. It reserves about a quarter of the engine's resources and allocates up to 8 CPUs and 32 GiB per container. Give Docker enough memory for an imaging budget of at least 8 GiB after that reserve. Retries reuse the study's saved allocation. Studies started with fixed settings resume with those settings.

On a shared machine, you can add `--max-cpus 8 --max-memory-gib 24` to honor your assigned share. The regular command processes verified pairs in order. The [Mac batch guide](docs/local_batch.md) covers processing several participants at once.

### Export analysis data

After `run` completes, export the verified XCP-D outputs and source quality measures.

```sh
python 03-imaging/run.py "$STUDY" export
```

Open `03-imaging/analysis/` in the study folder. The export includes volume-level motion and censoring, retained ROI time series, regional ALFF, ReHo and coverage, FreeSurfer statistics, and a labelled ROI-by-ROI Pearson FC matrix. Add `--format parquet` or `--format rds` for typed data frames. Cohort QC and research inclusion are decided in the review steps below. [File layout, validation, and loading examples](metrics_summary/README.md#analysis-data-from-a-completed-study)

### Review the images

When the whole group has finished, calculate its quality flags. This command uses the [study R environment](docs/seed_reproducibility.md).

```sh
python 03-imaging/run.py "$STUDY" iqms
```

Open `03-imaging/cohort-iqms/all_IQMs_with_QC_flags_clean.tsv` for the quality flags. Open the HTML reports listed in `visual_review.tsv`, whose path is printed by `run`. Look for brain outlines that do not line up or masks that miss part of the brain. Record your decision, name and date in the review table. [QC examples](https://doi.org/10.3389/fnimg.2022.1073734)

### Save the decisions

After reviewing the whole group, save the imaging decisions.

```sh
python 03-imaging/run.py "$STUDY" finalize --cohort-complete
```

### Check clinical eligibility

Put `DXSUM.csv` and `PTDEMOG.csv` in `LONI_download/clindata/`. Add `review/confirmed-st-absence.csv` with the columns below. Leave it header-only if the review found no confirmed slice-timing exclusions.

```csv
IMAGE_ID,PTID,MRI_STUDY_DATE,ST_STATUS,EVIDENCE_REF
```

```sh
python 03-imaging/run.py "$STUDY" clinical
```

**Open** the final imaging QC table printed by the script and `03-imaging/inclusion/inclusion_audit.tsv`. Together they tell you which scans can enter step 4.

**Next → [4 · Adjust for scanner differences](../04-harmonization/README.md)**
