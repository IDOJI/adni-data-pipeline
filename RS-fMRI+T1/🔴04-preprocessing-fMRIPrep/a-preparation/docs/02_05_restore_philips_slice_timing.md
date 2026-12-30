# Restore Philips slice timing

## Check the acquisition

For a Philips BOLD scan missing `SliceTiming`, [Step 4A](../README.md#run) checks the NFQ evidence referenced by the Step 1 selection receipt. It requires a unique match to the acquisition, including the participant and scan date. The series UID must match when available. Without a UID, the verified match must include the participant, date, series number and series time.

The timing must agree with the BOLD repetition time and slice count. Step 4A converts [NFQ times listed from inferior to superior](https://adni.loni.usc.edu/quick-start-guide-asset/MRI_tables.html) to seconds relative to the earliest slice. It uses the NIfTI orientation and [BIDS slice direction](https://bids-specification.readthedocs.io/en/stable/modality-specific-files/magnetic-resonance-imaging-data.html#timing-parameters) to order the values. An unresolved phase-encoding direction still holds the pair.

## Verify the repair

Review the matched NFQ row and the original and prepared BOLD JSON hashes in `metadata/preparation.json` under the binding folder. The repaired BOLD JSON follows the original BIDS path under `binding/metadata/`. The Step 1 receipt and matching NFQ row are recorded in the Step 4A audit. If the match is ambiguous or the timing conflicts with the image, [review the held pair](02_08_verify_image_pairs.md#read-the-decision).

[ADNI NFQ and slice order](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=1822) · [Sladky et al. (2011)](https://doi.org/10.1016/j.neuroimage.2011.06.078) · [Rutherford et al. (2026), preprint](https://doi.org/10.21203/rs.3.rs-11132707/v1) · [Timing evidence](../../../support/docs/00_09_stage_evidence.md#stage-4-b)
