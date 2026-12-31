# 🟥 Step 9 · Harmonize connectivity with ComBat

## 🟩 Purpose

Optionally adjust connectivity for scanner effects using one eligible scan per participant.

## 🟩 Input

- [Step 7 decisions](../🔴07-quality-control/README.md#output) and the matching [Step 8 export](../🔴08-export/README.md#output).
- Original XCP-D 4S256 connectivity and coverage from the study or merged cohort.
- [Reviewed scanner map](docs/07_01_fit_fc_harmonization.md#prepare-private-inputs) at `Step01_selection/1.clinical-data/scanners.tsv`. Require at least two site/scanner groups with five or more selected participants each.

<a id="run"></a>

## 🟩 Run 💝

- [Run options](docs/07_01_fit_fc_harmonization.md#run-options)
- [Scanner labels](docs/07_01_fit_fc_harmonization.md#prepare-private-inputs)
- [Audit checks](docs/07_01_fit_fc_harmonization.md#review-the-audit)
- [Interpret the fit](docs/07_01_fit_fc_harmonization.md#outputs-and-interpretation)

Set `REPO` and reuse Step 8’s `ADNI_WORK_DIR`. The block stops after `audit`. Run `fit` separately in the same shell after approval.

```sh
REPO="/path/to/adni-data-pipeline"
ADNI_WORK_DIR="/path/to/adni-work"
STEP_NAME="Step09_harmonization"
PREVIOUS_STEP="Step08_export"

harmonize_fc() {
  # Optional inputs shared by audit and fit
  # set -- "$@" --inclusion "$ADNI_WORK_DIR/Step07_quality-control/inclusion"
  # set -- "$@" --final-qc "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/final_qc_master.tsv"
  # set -- "$@" --scanners "$ADNI_WORK_DIR/Step01_selection/1.clinical-data/scanners.tsv"

  "$REPO/RS-fMRI+T1/.venv/bin/python" \
    "$REPO/RS-fMRI+T1/🔴09-harmonization/code/07_00_harmonize.py" \
    "$ADNI_WORK_DIR" --export-dir "$ADNI_WORK_DIR/$PREVIOUS_STEP" \
    --step-dir "$ADNI_WORK_DIR/$STEP_NAME" "$@"
}

# Audit the cohort and scanner groups
harmonize_fc audit

# Review audit/decisions.tsv and audit/batch_design.tsv under the Step 9 folder
# Confirm summary.status is audit_passed in audit/artifact.json and approve the groups
# harmonize_fc fit

# Use a fresh destination for each repeat
# harmonize_fc audit --output "$ADNI_WORK_DIR/$STEP_NAME/audit-2"
# harmonize_fc fit --output "$ADNI_WORK_DIR/$STEP_NAME/fit-2"
# harmonize_fc --help
```

- `--export-dir` — Step 8 export.
- `--step-dir` — Step 9 folder.
- `--inclusion` — Step 7 inclusion folder.
- `--final-qc` — Final QC master.
- `--scanners` — Scanner map.
- `--output` — Fresh directory for one command.
- `--help` — Show usage.

<a id="output"></a>

## 🟩 Output

### 🟨 Folder Tree

```text
$ADNI_WORK_DIR/
└── Step09_harmonization/
    ├── audit/
    │   ├── <PTID>/<PTID>_harmonization_audit.json  # Participant audit evidence
    │   ├── decisions.tsv
    │   ├── batch_design.tsv
    │   └── artifact.json
    └── fit/
        ├── <PTID>/<PTID>_harmonization_fit.json  # Participant fit evidence
        ├── decisions.tsv
        ├── batch_design.tsv
        ├── fc.npz
        ├── diagnostics.json
        └── artifact.json
```

Check `fit/artifact.json` for `fitted`. Compare original and adjusted FC in `fc.npz` and [review diagnostics](docs/07_01_fit_fc_harmonization.md#outputs-and-interpretation).

## 🟩 Next

[Pipeline overview](../README.md#steps-and-commands)

# 🟥 References

[Guides](docs/) · [Code](code/)
