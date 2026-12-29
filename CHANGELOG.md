# ADNI Data Pipeline release notes

## Unreleased · planned 0.1.0

- Follow [Steps 0–8](RS-fMRI+T1/README.md) in a single imaging directory. Python reads the source modules directly.
- Start with a synthetic scan-pairing example or choose an entry point by input format. The imaging guides now show what to verify before continuing.
- Step 3 builds BIDS sessions. [Step 4A](RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/a-preparation/) recovers missing BOLD metadata in separate JSON files and verifies pairs. [Step 4B](RS-fMRI+T1/🔴04-preprocessing-fMRIPrep/b-preprocessing/) runs MRIQC and fMRIPrep on eligible pairs. Existing cohorts keep their pinned receipt.
- Preview cohort decisions before finalizing imaging QC. Record outstanding reviews explicitly and check clinical eligibility separately.
- Use the [pairing study design](RS-fMRI+T1/support/docs/00_19_pairing_study.md) to plan validation of cross-date anatomical references. No cohort performance estimate accompanies this development version.

The [project citation](CITATION.cff) identifies the software. Record the exact commit with `git rev-parse HEAD`. [Imaging source history](RS-fMRI+T1/support/NOTICE.md) and [SNP credits](SNP/NOTICE.md) identify the underlying protocols.
