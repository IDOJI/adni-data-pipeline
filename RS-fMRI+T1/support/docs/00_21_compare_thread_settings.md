# Thread reproducibility trials

Compare OpenMP and ITK thread limits across full sessionwise fMRIPrep and XCP-D runs. The optional experiment uses isolated copies and leaves the production `fixed-seed-v1` settings intact.

[![The trial runner executes and compares thread settings. The priority launcher can start a frozen copy of the runner.](../../../.github/diagrams/04_00_code_threads.png)](../../../.github/diagrams/04_00_code_threads.png)

[Mermaid source](../../../.github/diagrams/04_00_code_threads.mmd) · [Thread trial code](../reproducibility/thread_trials/)

## Prepare the experiment

Copy the [example configuration](../reproducibility/thread_trials/thread_reproducibility.example.json) outside the repository. Set a new external `root`, a shared compute root with the five-subject limit, and the production status files. For each representative case, supply a one-visit configuration, its matching manifest and a successful fMRIPrep receipt with zero exit code and unchanged inputs. Supply the XCP-D configuration, FreeSurfer license and installed digest-pinned images.

Keep input data, seeds including skull stripping, scientific settings, templates, atlas, image digests, CPU budget and memory fixed. Change only `--omp-nthreads`, `OMP_NUM_THREADS` and `ITK_GLOBAL_DEFAULT_NUMBER_OF_THREADS`. BLAS and NumExpr stay at one thread. With a 12-CPU budget, `[1, 2, 4, 8, 12]` is an example candidate list. Even one numerical thread permits parallel workflow processes.

Trials run offline with `--pull never --network none`. fMRIPrep uses its image defaults, so all required templates must be available inside the image. If XCP-D needs additional files, set `templateflow` in the XCP-D configuration to a cache containing those files. The runner copies and hashes that cache for the experiment and gives each trial a separate copy.

Reserve space for all derivatives and one trial’s scratch. Each trial gets fresh BIDS, FreeSurfer, work and output directories. Set `prune_owned_work: true` only to discard successful trial scratch. Failed scratch, logs and derivatives remain available.

## Run

From `RS-fMRI+T1/`, initialize once, then inspect the plan and blockers. The root must match the configuration.

```sh
runner=support/reproducibility/thread_trials/00_27_test_threads.py
experiment=/ABS/new-thread-experiment
python "$runner" init --config /ABS/experiment.json &&
python "$runner" run --root "$experiment"
```

Run one trial at a time. The default route waits for idle production queues. Use a background process for long experiments.

```sh
python "$runner" run --root "$experiment" --execute --wait-idle --poll 60
```

Check progress with `python "$runner" status --root "$experiment"`. Regenerate `report.json` and `report.html` with `python "$runner" report --root "$experiment"`.

The runner uses the sessionwise backend, registration logging and XCP-D validation. Each `adni-repro-*` container records image identity, mounts, start, exit and wall time. The runner checks Docker limits and actual fMRIPrep and XCP-D TOML settings against the plan.

## Resume after a hold

Preserve the Python environment and frozen source hashes. Review controller and trial evidence after changes to the source, inputs, configuration, volume or Docker access. The experiment pins the filesystem device to prevent writes to a substitute directory. Reconnect the original volume before resuming. An incomplete trial requires review and a new experiment root.

## Optional priority admission

Use the recorded frozen runner with the [priority launcher](../reproducibility/thread_trials/00_28_priority.py). Confirm the old worker has released its lock. Review the plan before adding `--execute`.

```sh
priority=support/reproducibility/thread_trials/00_28_priority.py
frozen=/ABS/frozen-source/support/reproducibility/thread_trials/00_27_test_threads.py
python "$priority" --root "$experiment" --runner "$frozen"
```

The launcher holds the shared admission gate throughout the finite experiment. Already admitted jobs continue. New admissions wait until exit or failure releases the gate and subject lock. The experiment reserves one subject within the five-subject cap and preserves queue order. The launcher records its hash in `priority_scheduler.json`.

Admission requires a free slot and declared workflow memory for active jobs, the frozen experiment budget and a 1 GiB reserve. Raise the existing-subject estimate above 4000 MB with `--existing-memory-mb` as needed. A different experiment budget requires a new root. If the Docker API becomes unavailable, the launcher retains priority and waits. Resolve unaccounted containers or incomplete trials before starting another worker.

Use the same launcher with `--report-only` to rebuild the priority report.

## Compare results

At least three independent one-thread runs establish a frozen tolerance per case, product and column before candidate runs. Each candidate requires at least two repeats. Set the engineering floor and multiplier before testing. The bound is the larger of the floor and the maximum reference-pair difference multiplied by the factor (default 1.25). Identical references leave the floor as the bound.

The comparison requires successful execution, unchanged inputs, validated XCP-D outputs, identical product inventories, missingness, labels, censor choices and QC counts. It checks geometry, TR, CIFTI axes and brain models, and surface topology before comparing values.

- Numeric values use maximum, mean and 99th-percentile absolute differences and normalized RMSE. Masks and segmentations use label disagreement.
- The actual XCP-D design, denoised series and connectivity are endpoints. Unused CompCor columns are excluded. Compare the off-diagonal upper triangle of FC with row and column labels preserved.
- Image values and coordinates determine agreement independently of file compression. High correlation alone is insufficient.

## Interpret timing and tolerance

Missing runs remain `PENDING`. Execution and tolerance failures remain distinct. The default report marks interference as `CONFOUNDED_LOAD` and excludes affected timings. The priority report separates technical agreement from timing. It labels mixed-load ratios `observed_speedup_uncontrolled` and requires two isolated reference and two isolated candidate repetitions for controlled speedup.

`highest_tested_passing_threads` is the highest measured candidate passing all cases and repeats. `fastest_tested_passing_threads` also requires a speedup in every case and ranks candidates by geometric-mean speedup. Compare timings only under matched workloads, budgets and cache conditions.

Every report records `scientific_equivalence: not_established`. Three reference repeats are exploratory. A strict tolerance failure or unstable baseline requires endpoint review and a separately justified scientific margin. Results apply only to the tested inputs, protocols, hardware and thread counts.

## Evidence

- Chatelain et al. *A Numerical Variability Approach to Results Stability Tests and Its Application to Neuroimaging*. IEEE Transactions on Computers 74(1), 200–209 (2025), [DOI](https://doi.org/10.1109/TC.2024.3475586), [public manuscript](https://arxiv.org/html/2307.01373v2). The paper used numerical perturbations and random seeds for fMRIPrep 20.2.1 anatomy, with 30 samples per subject and condition. This experiment borrows the calibration principle and uses repeat runs with separate BOLD tolerances.
- Salari et al. *Accurate Simulation of Operating System Updates in Neuroimaging Using Monte-Carlo Arithmetic* (2021), [DOI](https://doi.org/10.1007/978-3-030-87735-4_2). Supports measuring numerical variability under controlled environment changes.
- Glatard et al. *Reproducibility of Neuroimaging Analyses across Operating Systems* (2015), [DOI](https://doi.org/10.3389/fninf.2015.00012). Includes ADNI-GO resting-state data and motivates intermediate-product comparisons.
- Li et al. *Moving beyond processing- and analysis-related variation in resting-state functional brain imaging* (2024), [DOI](https://doi.org/10.1038/s41562-024-01942-4). Motivates evaluating final connectivity, in addition to preprocessing. Its scope is processing variability.
