# 🟥 How does the T1w acquisition date affect sample retention and functional connectivity?

**Proposed software paper** — An Acquisition-Aware Pipeline for ADNI Resting-State fMRI: Evaluating the Impact of Anatomical Reference Selection on Sample Retention and Functional Connectivity

## 🟩 What to measure

| Question | Data needed | Primary result |
|---|---|---|
| How many BOLD scans and people could each rule retain? | One frozen [Step 1 inventory](../../🔴01-selection/README.md) and optional audited outcomes | Additional selected scans and distinct people compared with same-day selection, including people with multiple BOLD dates |
| Does changing the anatomical reference change the FC estimate? | Up to 20 previously unprocessed people, each with one BOLD, one same-day T1w and one different-date T1w | Participant-level mean absolute difference in Pearson connectivity before harmonization |
| What might explain a difference? | Registration panels, per-run QC and processing records | Paired registration Dice, frame retention, motion, coverage, timing and attrition |

[Rutherford et al.](https://arxiv.org/pdf/2602.03278v3) describe the [statMIND protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol) and the same-session T1w constraint in their exclusion workflow. [ADNI’s technical response](https://adni.loni.usc.edu/support/experts-knowledge-base/question/?QID=434) discusses using nearby structural data after a QC failure. These motivate a sensitivity analysis. The windows below are candidate research policies. Calendar-day matching is an operational baseline and may combine acquisitions from different sessions on that day. The comparison cannot reproduce an external cohort’s counts without identical inputs, study dates and exclusions.

This is a validation protocol and software implementation. No ADNI effect size, safe date threshold or equivalence claim has been established.

## 🟩 Try the study without private data

Run from `RS-fMRI+T1/` in the [installed environment](../../🔴00-installation/README.md#run). This smoke test creates temporary synthetic records and uses the actual selection and BIDS commands. It stops before imaging.

```sh
EXP="$(mktemp -d)"
TOY_ROOT="$EXP/example"
CLI=support/workflow/00_25_pairing_study.py
python support/reproducibility/00_24_run_pairing_example.py --root "$TOY_ROOT"
python "$CLI" compare-pairing "$TOY_ROOT" --out "$EXP/comparison"
printf 'ptid\tstatus\tevidence\tadvisory_clear\n999_S_9999\tunprocessed\tsynthetic\tyes\n' > "$EXP/history.tsv"
python "$CLI" plan-paired-pilot "$TOY_ROOT" --history "$EXP/history.tsv" --out "$EXP/pilot"
python support/reproducibility/00_24_run_pairing_example.py --root "$TOY_ROOT" --pilot-inputs "$EXP/pilot"
for arm in reference alternative
do
  python 🔴03-bids/code/02_00_prepare_bids.py "$EXP/pilot/$arm" "$EXP/pilot/$arm/Step02_dicom-to-nifti" &&
  python 🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py "$EXP/pilot/$arm"
done
python "$CLI" verify-paired-inputs "$EXP/pilot" --out "$EXP/inputs"
python "$CLI" evaluate-paired-fc "$EXP/pilot" --out "$EXP/evaluation"
python "$CLI" paper-report "$EXP/comparison" --evaluation "$EXP/evaluation" --out "$EXP/report"
cat "$EXP/report/report.md"
```

Check that one person contributes one same-day scan and two scans within 90 days. The third BOLD has tied candidates until a past-only policy removes the future candidate. The pilot uses I200 with I100 and I101. Expect a shortfall of 19, two unobserved runs and no FC estimate. The [offline fixture](../reproducibility/00_07_run_examples.md#offline-image-id-pairing-example) is unsuitable for actual preprocessing.

## 🟩 Compare the existing inventory

Use a separate, access-controlled experiment folder. Keep the original study, selection inputs, cohort snapshots and observations at their recorded paths. Each `--out` must be new and outside the checkout. Keep individual records, dates, Image IDs, review panels and receipt paths private.

```sh
ADNI_WORK_DIR="/path/to/private/study"
EXP="/path/to/private/pairing-experiment"
CLI=support/workflow/00_25_pairing_study.py
python "$CLI" compare-pairing "$ADNI_WORK_DIR" --out "$EXP/inventory"
cp -n "$EXP/inventory/observations_template.tsv" "$EXP/observations.tsv"
cp -n "$EXP/inventory/history_template.tsv" "$EXP/history.tsv"
```

The templates identify unique pairs and people. Every unreviewed status starts as `unknown`. Edit only the copies. For a metadata-only analysis, use the inventory directly as the input to `paper-report`. To include reviewed outcomes, run the comparison again after filling in `observations.tsv`.

```sh
python "$CLI" compare-pairing "$ADNI_WORK_DIR" \
  --observations "$EXP/observations.tsv" --out "$EXP/comparison"
```

Omit `--observations` for a metadata-only replay. A current `Step01_selection/images/07.run-manifest.json` must reproduce the approved mapping before the command varies the T1w pool. Freeze the ADNI download date, collection queries, quality inputs and confirmed exclusions. Rebuild Step 1 separately for an older selection format. Never rewrite a historical receipt.

### 🟨 How to record existing results

Prepare one tab-separated row per reviewed combination. Reconcile acquisition dates and **both** Image IDs against the session mapping, [Step 7 review](../../🔴07-quality-control/README.md) and [Step 8 exports](../../🔴08-export/README.md). Retain the supporting evidence privately. The importer checks keys and consistency. It cannot independently verify the reviewer's classification.

```tsv
ptid	epi_image_id	epi_date	t1_image_id	status	age	diagnosis
999_S_9999	I201	2020-01-09	I101	eligible	74	CN
```

- `completed` means processing and export succeeded with final eligibility unresolved. Use `eligible` or `excluded` only after a documented post-completion decision. These three states count as observed completions. Use `pending` for incomplete processing or a hold, `failed` for a documented failure and `unknown` for missing evidence. Absence of a row means unknown. A different T1w cannot inherit the original result.
- Optional `age` (years) and `diagnosis` describe the BOLD date. Keep them consistent across the two T1w rows and leave missing values blank. Preserve the separate [28-day clinical matching policy](00_08_research_validation_rules.md). The anatomical window never changes diagnosis matching.
- `decisions.tsv` records each BOLD under each policy. The signed gap is T1w date minus BOLD date. Windows include their boundaries at 0, ±90, ±180 and ±365 days. The unrestricted policy has no date limit. `past_only` permits the same date and any earlier date. All policies preserve participant identity, source QC, scanner and protocol checks. Unresolved top ties stay on hold.
- `policy_counts.tsv` separates distinct participants, BOLD acquisitions, participants with at least two distinct BOLD dates, gains over same-day selection, holds and exact-pair outcomes. `composition.tsv` groups selected and newly added BOLD scans by site, phase, vendor, model and diagnosis. Age means are scan-weighted. Report missingness and avoid summing participant counts across overlapping scanner or diagnostic groups.

## 🟩 Plan a paired pilot

Review **all sessions** before listing a person as unprocessed. Check old and current studies, scheduler history, active work, failures, attempts, archives and [ADNI advisories](https://adni.loni.usc.edu/news-publications/adni-data-advisory/). Record the scope and cutoff of that review. If a volume is unavailable or evidence is incomplete, mark the person `unknown`.

```tsv
ptid	status	evidence	advisory_clear
999_S_9999	unprocessed	synthetic-audit-01	yes
```

Supply `history.tsv` with one row per person. Only `unprocessed` with an evidence reference and `advisory_clear=yes` qualifies. Missing rows and `active`, `started`, `failed`, `completed` or `unknown` are ineligible. The source study is checked automatically. Repeat `--prior-study` for each additional study, or omit it when there are none. The local check looks for cohort membership, case records, participant directories and named logs. It can veto an entry even if only a different visit appears. A missing local record cannot prove that the person has never been processed.

```sh
python "$CLI" plan-paired-pilot "$ADNI_WORK_DIR" \
  --history "$EXP/history.tsv" --prior-study "/path/to/another/study" \
  --target 20 --seed 1123 --out "$EXP/pilot"
```

Inspect `screening.tsv`, `plan.tsv` and `download_ids.txt`. For each person the selector requires a unique same-day T1w and re-ranks after excluding that day to identify the closest passing alternative under Step 1 rules. It samples one qualifying BOLD per person with the recorded seed, then rotates through vendor and absolute-gap groups (1–90, 91–180, 181–365 and >365 days). This design spreads the pilot across acquisition conditions. It is not a prevalence sample. Report any shortfall. Never fill it with previously attempted people.

Two independent Step 1 studies live under `pilot/reference/` and `pilot/alternative/`. The selector replays the restricted source rows against the original QC and checks the resulting pairs. Only use a plan with a complete `artifact.json`. It records the exact receipts and selected count. A plan starts no jobs. Recheck for newly started work before processing.

### 🟨 Process the two conditions

Choose one route. Keep anatomy-dependent derivatives separate. Use the same source BOLD scan, modality metadata and conversion settings throughout.

**For external NIfTI/JSON files**, prepare a separate input folder under each arm's study using only the planned BOLD and that arm's T1w for each participant. Preserve the Step 2 naming and folder layout. Step 3 preserves its inputs and creates independent BIDS copies.

```sh
for arm in reference alternative
do
  study="$EXP/pilot/$arm"
  python 🔴03-bids/code/02_00_prepare_bids.py "$study" "$study/Step02_dicom-to-nifti"
done
```

**For DICOMs**, use the same download root but run [Step 2](../../🔴02-dicom-to-nifti/README.md) independently in each arm. Check that each output contains only the images selected for that arm before running Step 3.

```sh
DICOM="/path/to/downloads"
for arm in reference alternative
do
  study="$EXP/pilot/$arm"
  NIFTI_DIR="$study/Step02_dicom-to-nifti"
  python 🔴02-dicom-to-nifti/code/02_00_convert_dicom.py "$study" "$NIFTI_DIR" --dicom "$DICOM" &&
  python 🔴03-bids/code/02_00_prepare_bids.py "$study" "$NIFTI_DIR"
done
```

**For either route**, inspect both [conversion audits](../../🔴03-bids/README.md) before [Step 4A](../../🔴04-preprocessing-fMRIPrep/a-preparation/README.md). Then verify the BOLD series UID, NIfTI hash and acquisition metadata and check that the two T1w payloads differ before committing compute time. The pilot checks each BOLD JSON against its recorded hash and compares the metadata across arms after removing the verified `MatchedT1ImageID` field.

```sh
for arm in reference alternative
do
  python 🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py "$EXP/pilot/$arm"
done
python "$CLI" verify-paired-inputs "$EXP/pilot" --out "$EXP/inputs"
```

Review `inputs/input_checks.tsv`. Resolve discrepancies at the source. Keep all receipts unchanged. Stop if no pairs match. The following preview restricts both arms to exactly the same matched acquisitions.

```sh
LICENSE_FILE="/path/to/license.txt"
for arm in reference alternative
do
  study="$EXP/pilot/$arm"
  python 🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py "$study" \
    --pairs "$EXP/inputs/matched_keys.txt" --license "$LICENSE_FILE" --jobs 1 --dry-run
done
```

For an approved imaging run, repeat the [Step 4B](../../🔴04-preprocessing-fMRIPrep/b-preprocessing/README.md) command for each arm without `--dry-run`. Continue with [Step 5](../../🔴05-postprocessing-XCP-D/README.md) on each published cohort. Keep the arms separate. For each arm, [merge its batches](../../🔴06-archive-merge/README.md) if needed, [review eligibility](../../🔴07-quality-control/README.md) and [export eligible runs](../../🔴08-export/README.md) in the default TSV format. Use the same checkout, fixed seed 1123, pinned images and resource settings across arms. Step 4B uses the image defaults. Step 5 creates a separate XCP-D cache in each study. Check Step 5 allocation with `--max-jobs 1 --dry-run` and match the CPU and memory limits for both arms. Different effective profiles invalidate a pair. Preserve every failure and hold.

```sh
python "$CLI" prepare-paired-review "$EXP/pilot" --out "$EXP/review"
```

### 🟨 Blinded registration review

Use `prepare-paired-review` after Step 4B. The coordinator keeps the whole packet private, including `key.tsv`, `artifact.json`, and the unchanged blank `ratings.tsv`. Panel files are sensitive imaging derivatives even though their filenames and labels omit participant and arm identifiers.

The command matches each planned EPI–T1w session to the Step 4B publication hashes. It overlays cyan and amber T1w contours on the grayscale BOLD reference in 12 slices. The contours show 35% and 65% of the positive T1w intensity's 99th percentile. Both images must share a template. A common template across arms is preferred, first `MNI152NLin6Asym_res-2`, then `MNI152NLin2009cAsym`. Linear resampling aligns the display grids without fitting another registration. Missing matched images or publication receipts leave that arm unverified. A changed source file stops preparation.

1. Give the authorized reviewer only the `panels/<blind_id>.png` files and copied `ratings.tsv` rows for round 1, in the randomized order. Keep the linkage key and the second round hidden.
2. Review alignment of cortical boundaries, ventricles and deep structures across planes. Record `pass` for consistent alignment, `fail` for clear displacement or distortion, or `uncertain` when the panel is inconclusive. Document a reason for every failed or uncertain rating. Enter a stable reviewer code and an ISO date (`YYYY-MM-DD`). These panels support the pilot comparison and do not replace the full Step 7 review.
3. Release round 2 to the same reviewer at least 14 days after their corresponding first ratings, without revealing prior scores. It contains a random 20% of rendered panels, rounded up, under fresh IDs. Keep both rounds inside the approved study environment.
4. Combine the two scored worksheets into one separate TSV containing each issued ID exactly once. Preserve the six columns `blind_id`, `round`, `reviewer`, `review_date`, `decision`, and `reason`. First ratings determine arm status. Repeats estimate within-reviewer agreement and unweighted Cohen’s κ. A missing repeat sample or zero expected disagreement leaves κ undefined.

A subject-level T1w is accepted only when `preprocessed-pairs.json` links its hash to that exact EPI–T1w session. Keep both original rounds and their linkage key for reproducibility. Reissuing a packet generates different blind IDs and a new random repeat sample.

## 🟩 Evaluate the paired results

```sh
python "$CLI" evaluate-paired-fc "$EXP/pilot" \
  --review "$EXP/review" --ratings "$EXP/scored.tsv" \
  --half-width 0.01 --out "$EXP/evaluation"
python "$CLI" paper-report "$EXP/comparison" \
  --evaluation "$EXP/evaluation" --out "$EXP/report"
```

Omit both review flags for technical results only. To record failures before a completed export, pass `--failures "$EXP/failures.tsv"` with `ptid`, `arm` (`reference` or `alternative`), `epi_image_id`, `t1_image_id` and `evidence`. Document each failed run once. Resolve stale records before evaluation. A failure cannot override a completed export or an intake hold. An absent record is unobserved.

### 🟨 Read the results

| File | Interpretation |
|---|---|
| `evaluation/attempts.tsv` | One row per intended arm. Inspect intake holds, preprocessing without completed postprocessing, missing TSV exports, skipped runs, failures, QC, registration review, retained seconds and cumulative processing seconds. |
| `evaluation/paired_metrics.tsv` | One row per person. Inspect comparisons rejected for BOLD identity, processing profile, parcel order or retained-frame mismatch. Positive signed gaps indicate later T1w imaging. |
| `report/report.md` and `cohort_retention.png` | Selection denominators, newly retained scans and known outcomes. Run `paper-report` without `--evaluation` for the inventory alone. |
| `report/selection_reasons.tsv` and `composition.tsv` | Why scans were selected or held and how the composition changes across policies. Multiple flags can occur together. |
| `report/pilot_flow.tsv`, `pilot_qc.tsv` and `pilot_summary.json` | Run counts by arm, QC means with measure-specific denominators, uncertainty and repeated-rating agreement. Documented failures are divided by resolved runs. Report separate counts for unobserved, awaiting, held and skipped runs. |
| `report/paired_sensitivity.png` | Median FC differences and paired Dice changes by signed gap, when comparable pairs exist. Small groups can identify individuals even in aggregate plots. |

Review the logged seed, software revision, script hashes, receipt identities and `analysis_ready=false` in each private `artifact.json`. Time is the sum of available recorded attempts, including retries, when all three tools have timing evidence. It excludes queue waiting and is unsuitable as an elapsed wall-clock benchmark.

### 🟨 Define the analysis before examining results

1. Use every BOLD in one inventory as the denominator for the policy comparison. Report absolute counts and changes from same-day selection at each stage. Treat newly selected but unprocessed acquisitions as potential gains. For observed results, state the fraction with known outcomes for each rule. The newly retained cross-date group may differ systematically from those with same-day anatomy.
2. Within each pilot participant hold the BOLD series, NIfTI and sidecar hashes, processing settings, retained original volume indices, TR, atlas and parcel order fixed. Compare **pre-ComBat** 4S256Parcels Pearson matrices from the same seeded profile. Check the XCP-D QC status, at least 240 seconds retained, coverage of at least 0.5 in each ROI and complete finite symmetric matrices. Keep [Step 7 eligibility](../../🔴07-quality-control/README.md) separate.
3. For each comparable participant, average `|r_alternative − r_reference|` across the 32,640 unique upper-triangle edges, excluding the diagonal. Average those participant values with equal weights. Report the paired FC vector correlation as a secondary measure when both vectors vary, and registration Dice change as alternative minus reference. Inspect minimum coverage, mean FD, final DVARS, duration and failure reasons. Repeat the MAE summary in the subset with two passing blinded ratings. Report how many people were lost at each check.
4. The exploratory 95% interval for the mean uses a Student t critical value and the between-person standard deviation of these participant summaries. With fewer than two people it is unavailable. Edges are dependent and do not increase the sample size. For a future study, the approximate complete-pair count is `ceil((1.96 × SD / h)²)` with a minimum of two and no estimate when SD is zero or unknown. The example half-width `h = 0.01` in raw correlation units is a planning choice. Justify the desired precision and inflate for attrition before expansion.
5. Treat gap, phase, scanner and diagnosis comparisons as exploratory. The pilot requires both T1w options, so it cannot establish the safety of substituting anatomy in people with no same-day T1w. The anatomical scan can differ in quality and acquisition protocol as well as date. Report these limitations, missingness, and the uncertainty of small samples. A small MAE alone cannot establish interchangeability.

## 🟩 Prepare a submission

Report the software contribution separately from the empirical results. Include an input-to-output trace, a reproducible synthetic example, failure handling, exact software and container versions, the policy comparison, paired results and a flow diagram accounting for all losses. Cite [the software](../../../CITATION.cff) and [the source protocol](../pipeline/CITATION.cff) separately. Retain acknowledgements and provenance for adapted methods.

Before submitting, check the current [ADNI publication and acknowledgement guidance](https://adni.loni.usc.edu/help-faqs/faqs/), complete the applicable Data and Publications Committee review and inspect all small cells. Only share approved aggregate results and synthetic examples. Keep the person-level audit, image derivatives and private inputs outside the repository.
