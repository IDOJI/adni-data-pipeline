# 🟥 Step 9 · Harmonize connectivity with ComBat

## 🟩 Purpose

Optionally adjust connectivity for scanner effects using one eligible scan per participant.

## 🟩 Input

Use the [Step 8 export](../🔴08-export/README.md#output), [Step 7 imaging and clinical decisions](../🔴07-quality-control/README.md#output), archived XCP-D 4S256 connectivity and coverage, and [`Step01_selection/1.clinical-data/scanners.tsv`](docs/07_01_fit_fc_harmonization.md#prepare-private-inputs). Each of at least two scanner groups needs five or more selected participants.

Keep `Step01_selection/1.clinical-data/scanners.tsv` under the analysis workspace used in Steps 7 and 8. For a cohort merged from participant ZIPs, use the joint Step 7 finalization and the original XCP-D results in the merged study. Step 9 verifies each source configuration against the common processing policy before reading connectivity.

<a id="run"></a>

## 🟩 Run 💝

[Scanner labels](docs/07_01_fit_fc_harmonization.md#prepare-private-inputs) · [Audit checks](docs/07_01_fit_fc_harmonization.md#review-the-audit) · [Interpret the fit](docs/07_01_fit_fc_harmonization.md#outputs-and-interpretation)

Run the block in one shell. It stops after `audit`. Review the results before running the commented `fit` command in the same shell.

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

- `REPO` — Repository path.
- `ADNI_WORK_DIR` — Analysis workspace used in Step 8. For direct review after Step 5, use the original study folder.
- `PREVIOUS_STEP` / `--export-dir` — Step 8 folder containing the export for the selected QC configuration.
- `STEP_NAME` / `--step-dir` — Step 9 output folder containing separate `audit/` and `fit/` directories.

**Run in order**

1. `audit` — Check eligible scans, scanner groups and model design, then review the decisions and group counts.
2. `fit` — Fit ComBat after `audit_passed` and manual approval of the scanner groups.

**Options**

- `--inclusion` — Select the Step 7 folder containing `inclusion_audit.tsv` and `artifact.json`.
- `--final-qc` — Select a finalized `final_qc_master.tsv` with its adjacent `summary.json`.
- `--scanners` — Specify the reviewed scanner map, normally `Step01_selection/1.clinical-data/scanners.tsv`.
- `--output` — Choose a new result directory for the current command.
- `--help` — Show command usage and exit.

<a id="output"></a>

## 🟩 Output

### 🟨 Folder Tree

```text
$ADNI_WORK_DIR/
└── Step09_harmonization/
    ├── audit/
    │   ├── <PTID>/<PTID>_harmonization_audit.json  # Participant audit evidence
    │   ├── decisions.tsv
    │   └── batch_design.tsv
    └── fit/
        ├── <PTID>/<PTID>_harmonization_fit.json  # Participant fit evidence
        ├── decisions.tsv
        ├── batch_design.tsv
        ├── fc.npz
        └── diagnostics.json
```

`Step09_harmonization/fit/fc.npz` contains the original and adjusted connectivity. [Check `diagnostics.json`](docs/07_01_fit_fc_harmonization.md#outputs-and-interpretation) for changes in scanner effects and biological associations.

## 🟩 Next

[Pipeline overview](../README.md#steps-and-commands)

# 🟥 References

[Guides](docs/) · [Code](code/)
