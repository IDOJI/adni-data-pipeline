# XCP-D inputs and processing

[Run Step 5](../README.md#run) · [Check results](04_01_denoise_and_check_results.md#verify)

<a id="input"></a><a id="input-paths"></a>

## Study folder

Pass the study folder or its BIDS path. Complete Step 4B first. Step 5 verifies `03-imaging/preprocessed-pairs.json` against the binding, case records and published files, then mounts the complete fMRIPrep dataset read-only at `/input`. Each job selects one recorded subject, session and resting BOLD run. Earlier studies use the derivative paths recorded with their pairs.

```text
$ADNI_WORK_DIR/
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
└── 03-imaging/
    ├── preprocessed-pairs.json
    ├── xcpd.json
    ├── processed-pairs.json
    ├── cases/I<image-id>/
    └── postprocessing/<config-id>/
```

Step 5 publishes `derivatives/xcp_d/` only when at least one run succeeds. Each participant report links to session reports. The case archive preserves inputs, container arguments, QC and output hashes for each attempt.

<a id="processing-order"></a>

## Processing order

[![Runs that pass motion and duration checks proceed to denoising, censoring, regional measures and connectivity.](../../../.github/diagrams/04_00_postprocessing.png)](../../../.github/diagrams/04_00_postprocessing.png)

[Mermaid source](../../../.github/diagrams/04_00_postprocessing.mmd)

The first eligible run serves as a pilot. After validation, the scheduler can run other pairs concurrently. XCP-D censors frames with framewise displacement (FD) above 0.3 mm and requires at least 240 seconds of retained data. [XCP-D 26.2.0 methods](https://xcp-d.readthedocs.io/en/26.2.0/workflows.html)

## Resources

Append `--dry-run` to the [study command](../README.md#run) to preview job slots and the limiting resource. For a new study, set ceilings with `--max-cpus N`, `--max-memory-gib N` or `--max-jobs N`. The scheduler divides the available CPU budget among planned workers, reserves memory headroom and rechecks CPU, memory and free space before admitting another job. Each process uses one computational thread under the fixed-seed profile.

Step 5 reads the seed and FreeSurfer license from the preprocessing settings. It creates a writable TemplateFlow cache for XCP-D at `$ADNI_WORK_DIR/templateflow/` as needed. For a new run, use `--license PATH` or `--templateflow PATH` to select a different license or cache location. Existing runs keep the settings recorded in `03-imaging/xcpd.json`.

After all writers stop, [pack participant archives](../../README.md#archive-commands) for cohort review.

<a id="cleanup-work"></a>

## Remove temporary XCP-D files

[Step 5](../README.md#cleanup-work) keeps temporary files by default. With `--cleanup-xcpd-work`, Step 5 checks the session’s QC reports, execution records and output hashes as soon as its last run finishes. This frees space for other jobs while the cohort is still running. **Deletion is permanent.**

Step 5 removes a new work directory only when the successful attempt and its recorded `/job/work` mount match the paths planned before the run. On the host, each directory is `work/xcp_d/<config-id>/<subject>/<session>/<run-key>/attempt-<number>/`. Earlier studies use `attempt-<number>/work/` inside the pair archive. A redirected path or an output linked to temporary files blocks cleanup.

Dry runs leave files in place. Repeat the full option when resuming to clean up new attempts. Step 5 keeps pre-existing work directories, attempts resumed from `prepared` or `running`, and previously completed, failed, partial or skipped attempts. It also keeps fMRIPrep files, TemplateFlow and shared caches. The final cohort check still verifies the results before publishing `derivatives/xcp_d/`.

<a id="scripts"></a>

[Script roles, inputs and outputs](../code/README.md)

## Code relationships

Yellow nodes mark project scripts. Gray nodes mark data and external tools. Solid arrows show code dependencies. Dotted arrows show data or configuration passed between tools.

### XCP-D

The study command checks the Step 4B receipt and published files before scheduling XCP-D. Docker and Slurm share the run backend. The motion and Euler calculations adapt the [statMIND protocol](https://github.com/statMINDlab/ADNI_fMRI_protocol/tree/e8ed72ce1bd4e471a422ec4886ea536f5bb6f5c3).

[![The Step 5 coordinator verifies the preprocessing receipt and starts the seeded XCP-D runner. The backend launches the container and writes QC reports.](../../../.github/diagrams/04_00_code_xcpd.png)](../../../.github/diagrams/04_00_code_xcpd.png)

[Mermaid source](../../../.github/diagrams/04_00_code_xcpd.mmd) · [Postprocessing coordinator](../code/xcpd_integrated_qc/_04_17_postprocessing.py) · [Receipt verification](../../support/pipeline/_preprocessed_pairs.py)

### Optional atlas analysis

[![Atlas extraction uses the catalog, optional frame and run mappings, and shared spatial checks. The coverage diagnostic reads the extraction results.](../../../.github/diagrams/04_00_code_atlas.png)](../../../.github/diagrams/04_00_code_atlas.png)

[Mermaid source](../../../.github/diagrams/04_00_code_atlas.mmd) · [Atlas code](../code/atlas_bold/)
