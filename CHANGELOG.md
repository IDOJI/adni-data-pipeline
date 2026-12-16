# ADNI Data Pipeline release notes

## Unreleased · planned 0.1.0

- Start with a synthetic scan-pairing example or choose an entry point by input format. The eight imaging guides now show what to verify before continuing.
- Keep both Image IDs and acquisition dates in the BIDS mapping. A revised BIDS dataset has its own binding receipt. Select the intended receipt explicitly when more than one is available.
- Preview cohort decisions before finalizing imaging QC. Record outstanding reviews explicitly and check clinical eligibility separately.
- Use the [pairing study design](RS-fMRI/support/docs/00_19_pairing_study.md) to plan validation of cross-date anatomical references. No cohort performance estimate accompanies this development version.

The [project citation](CITATION.cff) identifies the software. Record the exact commit with `git rev-parse HEAD`. [Imaging source history](RS-fMRI/support/NOTICE.md) and [SNP credits](SNP/NOTICE.md) identify the underlying protocols.
