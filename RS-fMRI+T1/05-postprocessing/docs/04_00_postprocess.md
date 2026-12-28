# 04.00 · XCP-D postprocessing scripts

[Run postprocessing and find the results](../README.md#run).

<a id="input"></a><a id="input-paths"></a>

## 🟩 Input paths

The BIDS path identifies the study. Step 5 checks the Step 4 handoff and mounts the complete `derivatives/fmriprep/` dataset read-only at `/input`. Each job selects its recorded subject, session and BOLD run. After validation, the session’s outputs are available in `derivatives/xcp_d/`. The per-attempt archive records the inputs, container invocation, QC and output hashes.

```text
study/
├── derivatives/
│   ├── fmriprep/
│   │   ├── dataset_description.json
│   │   ├── sub-999S9999.html
│   │   └── sub-999S9999/ses-EPII901T1I902/func/
│   └── xcp_d/
│       ├── dataset_description.json
│       ├── sub-999S9999.html
│       └── sub-999S9999/ses-EPII901T1I902/func/
├── work/xcp_d/
└── 03-imaging/processed-pairs.json
```

Each participant report links to the individual session reports. Historical studies continue using the fMRIPrep and XCP-D locations recorded with the completed pairs.

<a id="processing-order"></a>

## 🟩 Processing order

[![Runs that pass motion and duration checks proceed to denoising, censoring, regional measures and connectivity.](../../../.github/diagrams/04_00_postprocessing.png)](../../../.github/diagrams/04_00_postprocessing.png)

[Mermaid source](../../../.github/diagrams/04_00_postprocessing.mmd)

The study profile uses an FD threshold of 0.3 mm and requires 240 seconds of retained data. Step 7 records final cohort inclusion. [XCP-D 26.2.0 methods](https://xcp-d.readthedocs.io/en/26.2.0/workflows.html)

Add `--dry-run` to preview available slots and the limiting resource. Cap this run with `--max-cpus`, `--max-memory-gib` or `--max-jobs`. The scheduler measures the first eligible acquisition and rechecks CPU, memory and free space before starting another.

New studies divide available CPU capacity evenly across planned workers. The scheduler reserves memory headroom and respects resource reservations. One thread per process preserves the fixed-seed profile. Completed studies can be [packed for cohort review](../../README.md#archive-commands) after all writers have stopped.

<a id="scripts"></a>

[Script roles, inputs and outputs](../code/README.md)

## 🟩 Code relationships

Yellow nodes show project scripts. Gray nodes show data and external tools.

Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

### 🟨 XCP-D

The stage command uses Docker. A separately launched Slurm task shares its backend. The backend uses 04_06 to verify pairs.

[![The postprocessing entry reaches the XCP-D backend through the imaging dispatcher and seeded runner. The backend checks pairs, launches the container and writes QC reports.](../../../.github/diagrams/04_00_code_xcpd.png)](../../../.github/diagrams/04_00_code_xcpd.png)

[Mermaid source](../../../.github/diagrams/04_00_code_xcpd.mmd) · [Dispatcher](../../04-preprocessing/code/sessionwise_preprocessing/_03_01_imaging.py) · [Shared coordinator](../../support/start/_imaging.py)

### 🟨 Optional atlas analysis

Atlas extraction uses a catalog, frame mappings and spatial checks. The coverage diagnostic reads the extraction results.

[![Atlas extraction uses the catalog, optional frame and run mappings, and shared spatial checks. The coverage diagnostic reads the extraction results.](../../../.github/diagrams/04_00_code_atlas.png)](../../../.github/diagrams/04_00_code_atlas.png)

[Mermaid source](../../../.github/diagrams/04_00_code_atlas.mmd) · [Atlas code](../code/atlas_bold/)

### 🟨 Optional thread trials

The trial runner compares thread settings. A priority wrapper can launch a frozen copy of the runner.

[![The trial runner executes and compares thread settings. A priority wrapper can launch a frozen copy of the runner.](../../../.github/diagrams/04_00_code_threads.png)](../../../.github/diagrams/04_00_code_threads.png)

[Mermaid source](../../../.github/diagrams/04_00_code_threads.mmd) · [Thread trial code](../code/reproducibility/)

[All stage guides](./)
