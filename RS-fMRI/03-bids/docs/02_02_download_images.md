# Download ADNI images

<a id="data-preparation"></a><a id="stage-2--download"></a>

## Prepare downloads

Sign in to [LONI IDA](https://ida.loni.usc.edu/login.jsp) with approved access. Export the T1w and resting-state collections with Image ID, participant, acquisition date and phase. Retain original visit labels, available UID and scanner fields, search criteria, source-table versions and data-freeze date.

Download the matching clinical, MRI QC, NFQ and deletion Study Files. Review every EPI and the full T1w reference pool before selecting downloads. Keep unknown QC pending and review unresolved ties and scan-level holds. T1w selection uses acquisition identity and date independently of the later clinical 28-day window. [Source QC](../../01-selection/docs/01_02_check_source_quality.md) · [Pair selection](../../01-selection/docs/01_03_pair_epi_t1w.md) · [Pairing criteria](../../01-selection/docs/01_04_pairing_criteria.md)

## Run

1. Download the images in `09.download-candidates.txt` from IDA and preserve the original filenames. `10.download-for-qc-review.csv` identifies candidates needing QC inspection. Existing downloads can be reconciled by image identity.
2. Run `nifti` to convert selected DICOM series into participant folders. Run `convert` on these folders to build BIDS, then `bind` to verify the Image ID, date, UID, hashes and headers against the binding receipt. Resolve SliceTiming only with unambiguous source evidence. Hold missing or conflicting inputs. [DICOM inventory](02_03_inventory_dicom.md) · [Conversion](02_04_convert_dicom.md) · [Pair verification](02_08_verify_image_pairs.md)
3. Keep session and run identities linked to their source series through imaging QC and scan-date clinical review. The upstream preparation scope covers ADNI GO/2/3. [Cohort review](../../07-quality-control/docs/06_00_review_cohort.md)

Keep the source archives, metadata and processing outputs outside Git.

```text
ADNI_DATA/                         # Outside this Git repository
├── LONI_download/
│   ├── zipped_imaging_data/
│   ├── meta_data/                 # Collection and download metadata
│   ├── sourcedata/                # DICOM
│   └── clindata/                  # Original clinical, QC and NFQ tables
├── nifti_from_dicom/              # One EPI or T1 NIfTI/JSON per selected acquisition
├── metadata/                      # Participant list and bids_session_mapping.tsv
├── bids/                          # Paired sessions and sourcedata/conversion evidence
├── derivatives/{fmriprep,xcp_d}/
├── config/                        # Generated actual upstream configuration
├── qc/{step3a,step3b,step4b,step5,step5c,step5d,step8}/
├── jobs/
├── logs/
└── results/
```

## Evidence and limits

Access and acquisition guidance come from ADNI. The repository records selection and verification rules separately. [ADNI FAQ](https://adni.loni.usc.edu/help-faqs/faqs/) · [Arani et al.](https://doi.org/10.1002/alz.14162) · [Stage evidence](../../support/docs/00_09_stage_evidence.md#stage-2)
