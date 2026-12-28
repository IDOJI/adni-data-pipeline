# 🟥 Runnable examples

## 🟩 Example runs

After [Python setup](../../00-installation/README.md#install-the-python-environment), choose one example. Each run uses a fresh directory outside the checkout.

| Start here | What you can verify |
|---|---|
| [Offline scan pairing](00_07_run_examples.md#offline-image-id-pairing-example) | Two synthetic BOLD–T1w pairs reach BIDS verification. A tie remains on hold. |
| [Offline analysis](00_07_run_examples.md#offline-synthetic-example) | Compare QC, clinical matching, region extraction and export with expected values. |
| [OpenNeuro images](00_07_run_examples.md#real-public-image-example) | Run the imaging tools on the bundled public data with Docker and your FreeSurfer license. |

## 🟩 Compare results

[Compare two runs](00_07_run_examples.md#compare-two-runs) to check numerical repeatability. To examine how the T1w date changes selection, try the [synthetic window comparison](../../../README.md#validation-and-benchmarks). The [pairing study](../docs/00_19_pairing_study.md) describes the separate checks needed on a research cohort.
