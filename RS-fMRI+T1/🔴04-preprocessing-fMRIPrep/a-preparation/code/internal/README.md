# 🟥 Step 4A · Internal files

## 🟩 Metadata recovery

Consult these helpers to trace how Step 4A fills a missing field in a copy of a Step 3 sidecar.

| Script | Description |
|---|---|
| [_02_29_prepare_metadata.py](metadata/_02_29_prepare_metadata.py) | Check file hashes and reciprocal Image IDs, save repaired copies and record the changes in `metadata/preparation.json`. |
| [_02_27_restore_phase_encoding.py](metadata/_02_27_restore_phase_encoding.py) | Recover a missing BOLD `PhaseEncodingDirection` from verified Mayo GO/2 and MRIQC records. |
| [_02_28_recover_timing.py](metadata/_02_28_recover_timing.py) | Match a Philips BOLD scan to its NFQ record and recover missing `SliceTiming`. |
| [_02_04_insert_philips_slicetiming.py](metadata/_02_04_insert_philips_slicetiming.py) | Parse Philips NFQ slice times and normalize series identifiers. |

## 🟩 Pair verification

Review these checks when the execution manifest shows a BOLD–T1w pair on hold.

| Script | Description |
|---|---|
| [_02_26_bind_pairs.py](bids_identity/_02_26_bind_pairs.py) | Check selection and conversion evidence against the images and record each pair’s readiness. |
| [_02_20_bind_images.py](bids_identity/_02_20_bind_images.py) | Check image identities and hashes using the shared validation rules, including for earlier selection formats. |

[Script index](../README.md) · [Philips timing source](../../docs/03_00_prepare.md#source) · [Shared validation rules](../../../../support/pipeline/_bound_plans.py)
