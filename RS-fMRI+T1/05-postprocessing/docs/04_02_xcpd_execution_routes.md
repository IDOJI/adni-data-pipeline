# XCP-D execution routes

Use the [Step 5 command](../README.md#run) with the verified sessionwise derivatives from Step 4. The XCP-D profile needs FreeSurfer outputs for Euler QC. The optional aCompCor volume profile omits FreeSurfer.

## Execution order and research decisions

Upstream 1–7 → S8/8.A metrics/review and S10 pre-QC → provisional XCP-D candidates → collect/human review → cohort-based S10 imaging-QC finalization → S9/9.A clinical validation → study-specific source/imaging/clinical inclusion checks.

S10 can start independently for pairs completed by S7. S9 clinical linkage can also run separately; revalidate 9.A against the selected runs if the S10 final imaging list changes. Step numbers identify roles rather than requiring strictly numerical execution.

Select both files in the 9.A handoff example from the same S10 finalization directory:

```sh
python 07-quality-control/code/_06_06_validate_clinical.py \
  --included /ABSOLUTE/PATH/finalization/final_included_runs.tsv \
  --scan-links /ABSOLUTE/PATH/finalization/clinical_scan_links.tsv \
  --dxsum /ABSOLUTE/PATH/DXSUM.csv --ptdemog /ABSOLUTE/PATH/PTDEMOG.csv \
  --output-dir /ABSOLUTE/PATH/clinical/run-001
```

## Use existing study results

After completing Step 4, run `python 05-postprocessing/code/04_00_postprocess.py "$ADNI_WORK_DIR"`. If multiple acquisitions share a dated output, review the scans and pass a text file with one reviewed EPI key per line via `--pairs`. Find per-scan logs under `03-imaging/cases/I<image-id>/` in the study folder.

If the cohort quality flags are already reviewed, pass their TSV via `--mriqc-flags` to `finalize`. To run `clinical` from existing outputs, pass the cohort's finalized `final_qc_master.tsv` via `--final-qc`, the source-QC directory via `--source-qc`, and the audited image-date links with ages via `--scan-links`.

## Scope not yet generalized

The live S6/S7 queue, raw-zip staging, flat-derivative-to-published-pair adapters, automatic intersections of source QC/8.A/clinical criteria for an actual cohort, and real Slurm/CIFTI execution require separate work. Do not bypass pair-receipt contracts or fabricate metadata to label previous calculations successful. Step 7.A (no FreeSurfer) and S10 (Euler required) are not directly compatible profiles.
