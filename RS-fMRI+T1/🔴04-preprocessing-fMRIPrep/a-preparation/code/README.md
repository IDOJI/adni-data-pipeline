# 🟥 Step 4A · Scripts

## 🟩 Default

Run Step 4A before Step 4B when you need to recover missing metadata or check which pairs are ready.

| Script | Description |
|---|---|
| [03_00_prepare.py](03_00_prepare.py) | Check Step 3 mappings and selection evidence, prepare corrected sidecars and write `07.binding-receipt.json` for Step 4B. |

## 🟩 Metadata recovery

Step 4A uses these helpers to fill missing fields in copies of the Step 3 sidecars.

| Script | Description |
|---|---|
| [_02_29_prepare_metadata.py](_02_29_prepare_metadata.py) | Check file hashes and reciprocal Image IDs, save repaired copies under `metadata/` and record changes in `metadata/preparation.json`. |
| [_02_27_restore_phase_encoding.py](_02_27_restore_phase_encoding.py) | Recover a missing BOLD `PhaseEncodingDirection` from verified Mayo GO/2 and MRIQC records. |
| [_02_28_recover_timing.py](_02_28_recover_timing.py) | Match a Philips BOLD scan to its NFQ record and recover missing `SliceTiming`. |
| [_02_04_insert_philips_slicetiming.py](_02_04_insert_philips_slicetiming.py) | Parse Philips NFQ slice times and normalize series identifiers. [statMIND](../docs/03_00_prepare.md#source) |

## 🟩 Pair verification

Review these checks when a selected BOLD–T1w pair is held before preprocessing.

| Script | Description |
|---|---|
| [_02_26_bind_pairs.py](bids_identity/_02_26_bind_pairs.py) | Check the selection receipt, conversion evidence and image files before writing the execution manifest and binding receipt. |
| [_02_20_bind_images.py](bids_identity/_02_20_bind_images.py) | Check image identity and hashes using the [shared validation rules](../../../support/pipeline/_bound_plans.py) and support earlier selection formats. |

## 🟩 Optional visit check

Use this command when your session list identifies visits by `VISCODE`.

| Script | Description |
|---|---|
| [02_19_validate_handoff.py](02_19_validate_handoff.py) | Validate retained BOLD visits, optionally check source QC grades and export MRIQC session lists. |

[Guides](../docs/README.md)
