# Four additional runs for the manuscript

This version adds a sequential, unattended batch of **four new independent runs**, compared against the existing original paper run (five histories in total). The simulator, floor plan, instance representation and condition-set construction are unchanged. The included reference outputs are the original analysis results, not new simulated data.

## Start on Windows

1. Extract the entire ZIP into a writable directory. Use Python 3.10+ installed normally on Windows. The existing `setup_python.bat` checks Python and installs missing dependencies. For closest environment matching, see `requirements-reference.txt` (the reference recording used Windows/Python 3.14).
2. Double-click **`run_four_experiments.bat`**. No separate simulation or analysis commands are needed. Do not start multiple copies of the batch in the same folder.
3. Each run starts with an empty learner in a fresh Python process, records 216,000 steps (120 simulated minutes at 30 Hz), and runs the existing base, cyclic/sensitivity and condition-lift analyzers. The four simulations and their analyses are executed sequentially to limit resource usage.
4. Open `results/repeat_batch_YYYYMMDD_HHMMSS/PAPER_RESULTS/OPEN_RESULTS.html`. For manuscript preparation, **return only `PAPER_RESULTS.zip`** from the same batch directory. No raw-data transfer is needed.

The full logs and intermediate analysis files remain local for auditability and recalculation. Plan for substantial free disk space (multiple gigabytes); do not delete recordings before checking the results. The total simulated duration of the four new runs is eight hours, which is not an estimate of actual computation time.

## Fixed repeat protocol

| History | Random seed | Initial heading |
|---|---:|---:|
| Original paper run (included results) | 20261127 | 180.000° |
| New 1 | 20261128 | 317.508° |
| New 2 | 20261129 | 95.016° |
| New 3 | 20261130 | 232.523° |
| New 4 | 20261131 | 10.031° |

Seeds are integer identifiers, not dates. Headings are deterministically spaced using the existing experiment's golden-angle rule. The original seed and heading are not repeated. The environment, starting position (6, 5.5 m), agent, obstacle, field controller, event-buffer capacity, simulation time, step count and analysis settings stay fixed. These repeats test variability over initial conditions and random seeds in the same environment; they do not isolate the effect of seed versus heading, establish cross-environment generalization, or test a knowledge-guided controller.

The original paper's evaluation is retained: full-run structural counts, the final 30% (84–120 min) as common test history within each run, 10-s guard, same condition-set support requirements, the 12–84 min contextual comparison, and the 10-s to 84-min cyclic and subsequent-event comparisons. Lift uses core satisfaction onset, a strictly future 0.5-s target horizon, target inactive and source present, at least 30 matches and at least ten expected events. The five source shifts are within-run sensitivity comparisons and do not count as additional independent histories. For exact implementation details see `ANALYSIS_METHODS.md` and `CONDITION_LIFT_ANALYSIS.md`.

## Final output

- `OPEN_RESULTS.html`: readable main results in a web browser (local file, no network).
- `READ_ME_FIRST.md`: the same primary comparison plus within-run changes and interpretation.
- `paper_table.csv`: original paper run, four new values, mean and range over the four new runs; early/late values use the same checkpoints as the paper.
- `within_run_changes.csv`: the difference between endpoints per run and the number of new runs showing an increase. A negative change is preserved. Percentage changes of coverage are in percentage points.
- `all_metrics.csv`: all 96 structural and evaluation metrics, raw run values, descriptive new-run mean/min/max/sample SD, and mean/min/max across all five histories. Missing/undefined rates are blank or NA, never zero-filled.
- `high_lift_examples.csv`: all qualifying early/late cores with lift >= 1.5, their baseline/conditional probability, observed matches/hits, and local integer identifiers. Probabilities here are fractions (0–1). Identity numbers are assigned per run, so they are not cross-run semantic identifiers.
- `run_manifest.json`: run plan, actual recording metadata, source checksums, and integrity results.

The headline results are deliberately compact: measurement/context generalization, numbers of condition-sets, contextual coverage, order flexibility and alternative contexts, counts of above-baseline cores (including >=1.5 lift), aggregate lift, and realized cyclic coverage. The complete CSV provides the additional Table I/II and figure metrics without requiring manual extraction. No individual core is forced to correspond across different runs. There are no automatic statistical-significance claims or causal claims.

## Interruption and recovery

The batch does not publish `PAPER_RESULTS.zip` until all four complete runs pass through the analysis. It saves `progress.json` after each run and reports errors. To request a clean stop during simulation, create an empty `STOP.txt` in the repeat batch directory. Analysis stages themselves run to completion unless interrupted externally. Remove `STOP.txt` before resuming.

Resume from a command prompt opened in the extracted code directory:

```bat
run_four_experiments.bat --resume "results\repeat_batch_YYYYMMDD_HHMMSS"
```

Completed recordings and completed analysis stages are reused. An incomplete recording is preserved under a new name and restarted from the beginning with its original seed and heading. There is no mid-learning resume. Incomplete analysis directories are likewise preserved and restarted. No raw recording is automatically deleted. A different code version or modified floor plan is rejected for the paper comparison.

For a new batch in a selected empty output path:

```bat
run_four_experiments.bat --output "D:\structural_agent_repeats"
```

To regenerate the final compact report after the four completed analyses, use `python analysis/summarize_repeats.py <batch-directory>`.

To check the included reference values without running the experiment, use `run_four_experiments.bat --reference-check`.

## Testing scope of this addition

The new reporting code was checked against the original reference analysis files; the reference values for counts, lift thresholds and cycles matched the manuscript. A synthetic four-row aggregation test checked the mean/range calculation and final ZIP creation. All four initial conditions were also tested with 60-step actual simulator runs. These are software checks, not new publication results. The full four 216,000-step recordings and their complete analyses have **not** been run here. The Windows BAT launch itself has not been executed in a Windows environment. The existing full-length analyzers are retained from the paper package.
