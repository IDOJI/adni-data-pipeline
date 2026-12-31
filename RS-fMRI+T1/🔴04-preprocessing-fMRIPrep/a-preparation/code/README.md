# 🟥 Step 4A · Scripts

| Origin<br>🟢 statMIND<br>🟡 Project | Script | Use | Role |
|:---:|---|---|---|
| 🟡 | [03_00_prepare.py](03_00_prepare.py) | **Default** · entry point | [Recover missing metadata and decide pair readiness.](#script-03-00) |
| 🟡 | [_02_29_prepare_metadata.py](_02_29_prepare_metadata.py) | **Default** · Step 4A | [Verify JSON records and update image metadata.](#script-02-29) |
| 🟡 | [_02_28_recover_timing.py](_02_28_recover_timing.py) | **Default** · Philips timing | [Check the NFQ match and derive slice timing.](#script-02-28) |
| 🟡 | [_02_26_bind_pairs.py](bids_identity/_02_26_bind_pairs.py) | **Default** · Step 4A | [Verify the selected pairs.](#script-02-26) |
| 🟡 | [_02_20_bind_images.py](bids_identity/_02_20_bind_images.py) | **Default** · Step 4A | [Check image identity and hashes.](#script-02-20) |
| 🟡 | [_02_27_restore_phase_encoding.py](_02_27_restore_phase_encoding.py) | **Default** · Step 4A | [Compare phase encoding and recover missing directions.](#script-02-27) |
| 🟢 | [_02_04_insert_philips_slicetiming.py](_02_04_insert_philips_slicetiming.py) | **Default** · Philips slice timing | [Restore missing Philips slice timing.](#script-02-04) |
| 🟡 | [02_19_validate_handoff.py](02_19_validate_handoff.py) | As needed · Visit-based handoff | [Validate visit-based session lists.](#script-02-19) |

<a id="script-03-00"></a>

## 🟩 [03_00_prepare.py](03_00_prepare.py)

Read the Step 3 participant mappings and the selection and QC evidence in each `subject.json`. Prepare copies of repaired sidecars and write a readiness decision for every pair. Step 4B reads `07.binding-receipt.json`.

<a id="script-02-29"></a>

## 🟩 [_02_29_prepare_metadata.py](_02_29_prepare_metadata.py)

Check the BIDS file hashes and reciprocal Image IDs. Save repaired JSON copies under `metadata/` and record the original and repaired hashes in `metadata/preparation.json`.

<a id="script-02-28"></a>

## 🟩 [_02_28_recover_timing.py](_02_28_recover_timing.py)

Use the recorded NFQ source to check the acquisition and recover missing Philips slice timing.

<a id="script-02-26"></a>

## 🟩 [_02_26_bind_pairs.py](bids_identity/_02_26_bind_pairs.py)

Check the selection receipt, conversion records and physical files. Write the execution manifest and binding receipt.

<a id="script-02-20"></a>

## 🟩 [_02_20_bind_images.py](bids_identity/_02_20_bind_images.py)

Check BIDS identity and file hashes through the [shared validation rules](../../../support/pipeline/_bound_plans.py). Write binding records for earlier selection formats.

<a id="script-02-27"></a>

## 🟩 [_02_27_restore_phase_encoding.py](_02_27_restore_phase_encoding.py)

Use the recorded Mayo GO/2 and MRIQC rows to recover a missing BOLD direction.

<a id="script-02-04"></a>

## 🟩 [_02_04_insert_philips_slicetiming.py](_02_04_insert_philips_slicetiming.py)

Parse the NFQ timing values and normalize series identifiers for the recovery checks.

<a id="script-02-19"></a>

## 🟩 [02_19_validate_handoff.py](02_19_validate_handoff.py)

Check retained BOLD visits and export MRIQC lists. The optional source QC check matches each EPI to its recorded grade.
