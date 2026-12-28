# ADNI Data Pipeline release notes

## Unreleased · planned 0.1.0

- Follow [Step 0 and the eight study steps](RS-fMRI+T1/README.md) in a single imaging directory. Python reads the source modules directly.
- Start with a synthetic scan-pairing example or choose an entry point by input format. The eight imaging guides now show what to verify before continuing.
- Keep both Image IDs and acquisition dates in the BIDS mapping. Step 3 records the latest verified dataset and binding receipt for Step 4. Existing cohorts keep their pinned receipt.
- Preview cohort decisions before finalizing imaging QC. Record outstanding reviews explicitly and check clinical eligibility separately.
- Use the [pairing study design](RS-fMRI+T1/support/docs/00_19_pairing_study.md) to plan validation of cross-date anatomical references. No cohort performance estimate accompanies this development version.

The [project citation](CITATION.cff) identifies the software. Record the exact commit with `git rev-parse HEAD`. [Imaging source history](RS-fMRI+T1/support/NOTICE.md) and [SNP credits](SNP/NOTICE.md) identify the underlying protocols.
